package org.nfs2.probe;

import java.io.Closeable;
import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.zip.CRC32;
import java.util.zip.DataFormatException;
import java.util.zip.Inflater;

/** Bounds-checked reader for the observed little-endian BFF v3 / flag-0 variant. */
public final class BffArchive implements Closeable {
    private static final long HEADER = 0x130L, NAMES_BASE_ADJUST = 0x438L, NAMES_ADJUST = 0x308L;
    private static final int INDEX_SIZE = 0x2a, NAME_RECORD_SIZE = 0x10, MAX_ENTRIES = 1_000_000;
    private static final long MAX_ENTRY = 512L << 20, CACHE_MAX = 64L << 20, CACHE_ENTRY_MAX = 16L << 20;

    public interface XMemDecoder {
        byte[] decode(byte[] input, long expectedSize, long expectedStoredCrc32) throws IOException;
    }

    public static final class Entry {
        public final int index, compressionType;
        public final String name, extension;
        public final long offset, compressedSize, uncompressedSize, storedCrc32;
        private Entry(int i, String n, long o, long p, long u, int t, long c, String x) {
            index=i; name=n; offset=o; compressedSize=p; uncompressedSize=u;
            compressionType=t; storedCrc32=c; extension=x;
        }
        public int getIndex() { return index; }
        public String getName() { return name; }
        public long getOffset() { return offset; }
        public long getCompressedSize() { return compressedSize; }
        public long getUncompressedSize() { return uncompressedSize; }
        public int getCompressionType() { return compressionType; }
        public long getStoredCrc32() { return storedCrc32; }
        public String getExtension() { return extension; }
        public String getCompressionName() {
            switch (compressionType) {
                case 0: return "stored"; case 1: return "zlib";
                case 2: return "xmem"; case 3: return "oodle";
                default: return "unknown-" + compressionType;
            }
        }
    }

    private static final class Range {
        final long start, end; final int index;
        Range(long s, long e, int i) { start=s; end=e; index=i; }
    }

    private final RandomAccessFile file;
    private final long fileLength;
    private final List<Entry> entries;
    private final Map<String, List<Entry>> byName = new TreeMap<>();
    private final LinkedHashMap<Integer, byte[]> cache = new LinkedHashMap<>(16, .75f, true);
    private long cachedBytes;
    private volatile boolean closed;

    private BffArchive(RandomAccessFile f, long length, List<Entry> parsed) {
        file=f; fileLength=length; entries=Collections.unmodifiableList(parsed);
        for (Entry e : entries) byName.computeIfAbsent(e.name, k -> new ArrayList<>()).add(e);
    }

    public static BffArchive open(File source) throws IOException {
        if (source == null || !source.isFile()) throw new IOException("BFF source is not a regular file");
        RandomAccessFile f = new RandomAccessFile(source, "r");
        try { long n=f.length(); return new BffArchive(f, n, parse(f, n)); }
        catch (IOException | RuntimeException e) {
            try { f.close(); } catch (IOException close) { e.addSuppressed(close); }
            throw e;
        }
    }

    public List<Entry> getEntries() { return entries; }
    public int getEntryCount() { return entries.size(); }
    public Map<String,Integer> getCompressionCounts() {
        Map<String,Integer> counts=new TreeMap<>();
        for (Entry e:entries) counts.put(e.getCompressionName(), counts.getOrDefault(e.getCompressionName(),0)+1);
        return Collections.unmodifiableMap(counts);
    }
    public Entry findUnique(String name) throws IOException {
        ensureOpen(); List<Entry> found=byName.get(name);
        if (found==null || found.isEmpty()) throw new IOException("BFF entry not found: "+name);
        if (found.size()!=1) throw new IOException("BFF entry name is ambiguous: "+name);
        return found.get(0);
    }

    public synchronized byte[] readEntry(Entry e, XMemDecoder decoder) throws IOException {
        ensureOpen();
        if (e==null || e.index<0 || e.index>=entries.size() || entries.get(e.index)!=e)
            throw new IOException("entry does not belong to this BFF archive");
        byte[] hit=cache.get(e.index); if (hit!=null) return hit.clone();
        if (e.compressedSize>MAX_ENTRY || e.uncompressedSize>MAX_ENTRY
                || e.compressedSize>Integer.MAX_VALUE || e.uncompressedSize>Integer.MAX_VALUE)
            throw new IOException("entry exceeds the 512 MiB runtime safety limit: "+e.name);
        byte[] payload=readAt(e.offset,(int)e.compressedSize);
        long actual=storedCrc(payload);
        if (actual!=e.storedCrc32) throw new IOException(String.format(
                "stored CRC32 mismatch for %s: index=%08x actual=%08x",e.name,e.storedCrc32,actual));
        final byte[] decoded;
        if (e.compressionType==0) {
            if (e.compressedSize!=e.uncompressedSize) throw new IOException("stored entry size mismatch: "+e.name);
            decoded=payload;
        } else if (e.compressionType==1) {
            decoded=decodeZlib(payload,(int)e.uncompressedSize,e.name);
        } else if (e.compressionType==2) {
            if (decoder==null) throw new IOException("XMem decoder unavailable for "+e.name);
            decoded=decoder.decode(payload,e.uncompressedSize,e.storedCrc32);
            if (decoded==null || decoded.length!=e.uncompressedSize)
                throw new IOException("XMem decoder returned unexpected output size for "+e.name);
        } else throw new IOException("unsupported BFF compression type "+e.getCompressionName()+" for "+e.name);
        if (decoded.length<=CACHE_ENTRY_MAX) {
            byte[] copy=decoded.clone();
            while (cachedBytes+copy.length>CACHE_MAX && !cache.isEmpty()) {
                Map.Entry<Integer,byte[]> oldest=cache.entrySet().iterator().next();
                cachedBytes-=oldest.getValue().length; cache.remove(oldest.getKey());
            }
            cache.put(e.index,copy); cachedBytes+=copy.length;
        }
        return decoded;
    }

    public synchronized void clearDecodedCache() { cache.clear(); cachedBytes=0; }
    @Override public synchronized void close() throws IOException {
        if (!closed) { closed=true; clearDecodedCache(); file.close(); }
    }
    private void ensureOpen() throws IOException { if (closed) throw new IOException("BFF archive is closed"); }
    private byte[] readAt(long offset,int length) throws IOException {
        if (offset<0 || length<0 || offset>fileLength || length>fileLength-offset)
            throw new IOException("read range is outside the BFF file");
        byte[] b=new byte[length]; file.seek(offset); file.readFully(b); return b;
    }

    private static List<Entry> parse(RandomAccessFile f,long length) throws IOException {
        if (length<HEADER) throw new IOException("file is too short for a BFF header");
        byte[] sig=readAt(f,length,0,4);
        if (sig[0]!=0x20 || sig[1]!='K' || sig[2]!='A' || sig[3]!='P') throw new IOException("unrecognized BFF signature");
        long version=u32(f,length,4)&0xffL;
        if (version!=3) throw new IOException("unsupported BFF version "+version+"; only v3 is supported");
        long count=u32(f,length,8);
        if (count>MAX_ENTRIES) throw new IOException("BFF entry count exceeds safety limit: "+count);
        long indexSize=u32(f,length,0x118);
        if (indexSize!=count*INDEX_SIZE) throw new IOException("BFF index size mismatch");
        if (u8(f,length,0x12d)!=0) throw new IOException("unsupported BFF format flag; observed archives use 0");
        long namesField=u32(f,length,0x120);
        if (namesField<NAMES_ADJUST) throw new IOException("BFF names-size field is invalid");
        long namesSize=namesField-NAMES_ADJUST, namesBase=NAMES_BASE_ADJUST+indexSize;
        if (namesBase>length || namesSize>length-namesBase) throw new IOException("BFF names region exceeds file bounds");
        long namesEnd=namesBase+namesSize;
        if (count*NAME_RECORD_SIZE>namesSize) throw new IOException("BFF name-reference table exceeds names region");
        List<Entry> entries=new ArrayList<>((int)count); List<Range> ranges=new ArrayList<>();
        for (int i=0;i<(int)count;i++) {
            long pos=HEADER+(long)i*INDEX_SIZE, offset=u64(f,length,pos+8);
            long packed=u32(f,length,pos+16), unpacked=u32(f,length,pos+20);
            int type=(int)u8(f,length,pos+32); long crc=u32(f,length,pos+34);
            String ext=asciiZ(readAt(f,length,pos+38,4));
            if (type<0 || type>3) throw new IOException("entry "+i+" has unsupported compression type "+type);
            if (offset<namesEnd) throw new IOException("entry "+i+" payload overlaps BFF metadata");
            if (offset>length || packed>length-offset) throw new IOException("entry "+i+" payload exceeds file bounds");
            if (packed>0) ranges.add(new Range(offset,offset+packed,i));
            long nameOffset=u64(f,length,namesBase+(long)i*NAME_RECORD_SIZE);
            if (nameOffset<namesBase || nameOffset>=namesEnd) throw new IOException("entry "+i+" name offset is outside names region");
            int nameLength=(int)u8(f,length,nameOffset);
            if (nameLength>namesEnd-nameOffset-1) throw new IOException("entry "+i+" name exceeds names region");
            String name=new String(readAt(f,length,nameOffset+1,nameLength),StandardCharsets.UTF_8);
            if (name.isEmpty()) throw new IOException("entry "+i+" has an empty name");
            entries.add(new Entry(i,name,offset,packed,unpacked,type,crc,ext));
        }
        ranges.sort(Comparator.comparingLong(r->r.start)); long end=-1; int previous=-1;
        for (Range r:ranges) { if (r.start<end) throw new IOException("BFF payload overlap between entries "+previous+" and "+r.index); end=r.end; previous=r.index; }
        return entries;
    }
    private static byte[] readAt(RandomAccessFile f,long length,long offset,int size) throws IOException {
        if (offset<0 || size<0 || offset>length || size>length-offset) throw new IOException("BFF read range is outside file bounds");
        byte[] b=new byte[size]; f.seek(offset); f.readFully(b); return b;
    }
    private static long u8(RandomAccessFile f,long n,long o) throws IOException { return readAt(f,n,o,1)[0]&0xffL; }
    private static long u32(RandomAccessFile f,long n,long o) throws IOException {
        byte[] b=readAt(f,n,o,4); return (b[0]&255L)|((b[1]&255L)<<8)|((b[2]&255L)<<16)|((b[3]&255L)<<24);
    }
    private static long u64(RandomAccessFile f,long n,long o) throws IOException {
        byte[] b=readAt(f,n,o,8); if ((b[7]&0x80)!=0) throw new IOException("unsigned BFF offset exceeds Java range");
        long v=0; for(int i=7;i>=0;i--) v=(v<<8)|(b[i]&255L); return v;
    }
    private static String asciiZ(byte[] b) { int end=0; while(end<b.length && b[end]!=0) end++; return new String(b,0,end,StandardCharsets.US_ASCII); }
    private static byte[] decodeZlib(byte[] payload,int expectedSize,String name) throws IOException {
        Inflater inflater=new Inflater();
        byte[] output=new byte[expectedSize];
        byte[] overflow=new byte[1];
        int written=0;
        try {
            inflater.setInput(payload);
            while (!inflater.finished()) {
                int count;
                if (written<output.length) {
                    count=inflater.inflate(output,written,output.length-written);
                    written+=count;
                } else {
                    count=inflater.inflate(overflow,0,1);
                    if (count>0) throw new IOException("zlib output exceeds declared size for "+name);
                }
                if (inflater.finished()) break;
                if (inflater.needsDictionary()) throw new IOException("zlib stream requires a preset dictionary for "+name);
                if (inflater.needsInput()) throw new IOException("truncated zlib stream for "+name);
                if (count==0) throw new IOException("zlib decoder made no progress for "+name);
            }
            if (written!=expectedSize)
                throw new IOException("zlib output size mismatch for "+name+": expected "+expectedSize+" actual "+written);
            if (inflater.getRemaining()!=0)
                throw new IOException("zlib stream has trailing compressed bytes for "+name);
            return output;
        } catch (DataFormatException error) {
            throw new IOException("invalid zlib stream for "+name,error);
        } finally {
            inflater.end();
        }
    }
    private static long storedCrc(byte[] payload) { CRC32 c=new CRC32(); c.update(payload); return (~c.getValue())&0xffffffffL; }
}
