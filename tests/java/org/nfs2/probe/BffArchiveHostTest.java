package org.nfs2.probe;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.util.Map;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.zip.DeflaterOutputStream;
import java.util.zip.CRC32;

public final class BffArchiveHostTest {
    private static final byte[] XMEM = {(byte)0xff,0,3,0,19,0,0x30,0x30,0,1,0,0,0,1,0,0,0,1,0,0,0,0x61,0x62,0x63,0,0,0,0,0};
    public static void main(String[] args) throws Exception {
        storedAndCache(); xmemBridgeAndCache();
        if (System.getProperty("nfs2.jni.library") != null) testNativeJniBridge();
        zlibDecodesAndCaches(); zlibDecodesEmptyOutput(); rejectsMalformedZlib(); rejectsTruncatedZlib();
        rejectsZlibSizeMismatch(); rejectsZlibShortOutput(); rejectsZlibBadAdler32(); rejectsZlibTrailingBytes();
        rejectsBadCrc(); rejectsUnsupportedType(); rejectsBadSignature();
        if (args.length>0) inspectRealArchive(new File(args[0]));
        System.out.println("BFF Java host tests passed.");
    }
    private static void storedAndCache() throws Exception {
        File f=fixture("menu/test.bin",0,4,new byte[]{'D','A','T','A'},false);
        BffArchive a=BffArchive.open(f);
        try {
            check(a.getEntryCount()==1,"entry count");
            Map<String,Integer> counts=a.getCompressionCounts(); check(counts.get("stored")==1,"stored count");
            BffArchive.Entry e=a.findUnique("menu/test.bin");
            byte[] first=a.readEntry(e,null); check(new String(first,"US-ASCII").equals("DATA"),"stored read");
            first[0]='X'; check(new String(a.readEntry(e,null),"US-ASCII").equals("DATA"),"cache isolation");
            a.clearDecodedCache(); check(a.readEntry(e,null).length==4,"cache clear");
            a.close(); expectIo(()->a.readEntry(e,null),"closed");
        } finally { a.close(); Files.deleteIfExists(f.toPath()); }
    }
    private static void xmemBridgeAndCache() throws Exception {
        File f=fixture("audio/test.fsb",2,3,XMEM,false); AtomicInteger calls=new AtomicInteger();
        try(BffArchive a=BffArchive.open(f)) {
            BffArchive.Entry e=a.findUnique("audio/test.fsb");
            BffArchive.XMemDecoder decoder=(input,size,crc)->{
                calls.incrementAndGet(); check(input.length==XMEM.length,"payload length");
                check(size==3,"expected output size"); check(crc==crc(XMEM),"stored CRC arg");
                return new byte[]{'a','b','c'};
            };
            check(new String(a.readEntry(e,decoder),"US-ASCII").equals("abc"),"XMem decode");
            a.readEntry(e,decoder); check(calls.get()==1,"XMem cache hit");
        } finally { Files.deleteIfExists(f.toPath()); }
    }
    private static void testNativeJniBridge() throws Exception {
        byte[] decoded = MainActivity.nativeDecodeXMem(XMEM, 3, crc(XMEM));
        check(new String(decoded, "US-ASCII").equals("abc"), "native JNI XMem decode");
        expectIo(() -> MainActivity.nativeDecodeXMem(XMEM, 3, crc(XMEM) ^ 1L), "status -3");
    }
    private static void rejectsBadCrc() throws Exception {
        File f=fixture("bad.bin",0,4,new byte[]{'D','A','T','A'},true);
        try(BffArchive a=BffArchive.open(f)){ expectIo(()->a.readEntry(a.getEntries().get(0),null),"CRC32 mismatch"); }
        finally { Files.deleteIfExists(f.toPath()); }
    }
    private static void zlibDecodesAndCaches() throws Exception {
        byte[] payload=zlib(new byte[]{'D','A','T','A'});
        File f=fixture("zlib/test.bin",1,4,payload,false);
        try(BffArchive a=BffArchive.open(f)) {
            BffArchive.Entry e=a.getEntries().get(0);
            byte[] decoded=a.readEntry(e,null);
            check(Arrays.equals(decoded,new byte[]{'D','A','T','A'}),"zlib decode");
            decoded[0]='X';
            check(Arrays.equals(a.readEntry(e,null),new byte[]{'D','A','T','A'}),"zlib cache isolation");
        } finally { Files.deleteIfExists(f.toPath()); }
    }
    private static void zlibDecodesEmptyOutput() throws Exception {
        File f=fixture("zlib/empty.bin",1,0,zlib(new byte[0]),false);
        try(BffArchive a=BffArchive.open(f)) {
            check(a.readEntry(a.getEntries().get(0),null).length==0,"empty zlib output");
        } finally { Files.deleteIfExists(f.toPath()); }
    }
    private static void rejectsMalformedZlib() throws Exception {
        File f=fixture("zlib/bad.bin",1,4,new byte[]{1,2,3,4},false);
        try(BffArchive a=BffArchive.open(f)){ expectIo(()->a.readEntry(a.getEntries().get(0),null),"zlib"); }
        finally { Files.deleteIfExists(f.toPath()); }
    }
    private static void rejectsTruncatedZlib() throws Exception {
        byte[] compressed=zlib(new byte[]{'D','A','T','A'});
        byte[] payload=Arrays.copyOf(compressed,compressed.length-1);
        File f=fixture("zlib/truncated.bin",1,4,payload,false);
        try(BffArchive a=BffArchive.open(f)){ expectIo(()->a.readEntry(a.getEntries().get(0),null),"truncated"); }
        finally { Files.deleteIfExists(f.toPath()); }
    }
    private static void rejectsZlibSizeMismatch() throws Exception {
        File f=fixture("zlib/large.bin",1,3,zlib(new byte[]{'D','A','T','A'}),false);
        try(BffArchive a=BffArchive.open(f)){ expectIo(()->a.readEntry(a.getEntries().get(0),null),"exceeds declared size"); }
        finally { Files.deleteIfExists(f.toPath()); }
    }
    private static void rejectsZlibShortOutput() throws Exception {
        File f=fixture("zlib/short.bin",1,5,zlib(new byte[]{'D','A','T','A'}),false);
        try(BffArchive a=BffArchive.open(f)){ expectIo(()->a.readEntry(a.getEntries().get(0),null),"size mismatch"); }
        finally { Files.deleteIfExists(f.toPath()); }
    }
    private static void rejectsZlibBadAdler32() throws Exception {
        byte[] payload=zlib(new byte[]{'D','A','T','A'});
        payload[payload.length-1]^=1;
        File f=fixture("zlib/adler.bin",1,4,payload,false);
        try(BffArchive a=BffArchive.open(f)){ expectIo(()->a.readEntry(a.getEntries().get(0),null),"invalid zlib"); }
        finally { Files.deleteIfExists(f.toPath()); }
    }
    private static void rejectsZlibTrailingBytes() throws Exception {
        byte[] compressed=zlib(new byte[]{'D','A','T','A'});
        byte[] payload=Arrays.copyOf(compressed,compressed.length+1);
        payload[payload.length-1]=0x55;
        File f=fixture("zlib/trailing.bin",1,4,payload,false);
        try(BffArchive a=BffArchive.open(f)){ expectIo(()->a.readEntry(a.getEntries().get(0),null),"trailing"); }
        finally { Files.deleteIfExists(f.toPath()); }
    }
    private static void rejectsUnsupportedType() throws Exception {
        File f=fixture("oodle.bin",3,4,new byte[]{'D','A','T','A'},false);
        try(BffArchive a=BffArchive.open(f)){ expectIo(()->a.readEntry(a.getEntries().get(0),null),"unsupported"); }
        finally { Files.deleteIfExists(f.toPath()); }
    }
    private static byte[] zlib(byte[] input) throws IOException {
        ByteArrayOutputStream bytes=new ByteArrayOutputStream();
        try(DeflaterOutputStream stream=new DeflaterOutputStream(bytes)) { stream.write(input); }
        return bytes.toByteArray();
    }
    private static void rejectsBadSignature() throws Exception {
        File f=fixture("bad.bin",0,4,new byte[]{'D','A','T','A'},false);
        byte[] b=Files.readAllBytes(f.toPath()); b[0]='X'; Files.write(f.toPath(),b);
        try { expectIo(()->BffArchive.open(f),"signature"); } finally { Files.deleteIfExists(f.toPath()); }
    }
    private static File fixture(String name,int type,int unpacked,byte[] payload,boolean badCrc) throws IOException {
        byte[] n=name.getBytes("UTF-8"); int index=0x2a, base=0x438+index, names=0x10+1+n.length, data=base+names;
        byte[] b=new byte[data+payload.length]; ByteBuffer h=ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN);
        b[0]=' '; b[1]='K'; b[2]='A'; b[3]='P'; h.putInt(4,0x10400003); h.putInt(8,1);
        h.putInt(0x118,index); h.putInt(0x120,names+0x308); b[0x12d]=0;
        h.putLong(0x138,data); h.putInt(0x140,payload.length); h.putInt(0x144,unpacked);
        b[0x150]=(byte)type; h.putInt(0x152,(int)(crc(payload)^(badCrc?1:0)));
        b[0x156]='d'; b[0x157]='a'; b[0x158]='t'; h.putLong(base,base+0x10L);
        b[base+0x10]=(byte)n.length; System.arraycopy(n,0,b,base+0x11,n.length);
        System.arraycopy(payload,0,b,data,payload.length);
        File f=File.createTempFile("nfs2-bff-",".bff"); Files.write(f.toPath(),b); return f;
    }
    private static long crc(byte[] b) { CRC32 c=new CRC32(); c.update(b); return (~c.getValue())&0xffffffffL; }
    private static void inspectRealArchive(File f) throws Exception {
        try(BffArchive a=BffArchive.open(f)) {
            int xmem=0; for(BffArchive.Entry e:a.getEntries()) if(e.getCompressionType()==2) xmem++;
            check(a.getEntryCount()>0 && xmem>0,"real BFF metadata");
            for(BffArchive.Entry e:a.getEntries()) if(e.getCompressionType()==0)
                check(a.readEntry(e,null).length==e.getUncompressedSize(),"real stored entry");
            BffArchive.Entry smallest=null;
            for(BffArchive.Entry e:a.getEntries()) if(e.getCompressionType()==2 && e.getUncompressedSize()>0
                    && (smallest==null || e.getUncompressedSize()<smallest.getUncompressedSize())) smallest=e;
            final BffArchive.Entry selected=smallest;
            BffArchive.XMemDecoder decoder;
            if (System.getProperty("nfs2.jni.library") != null) {
                decoder = MainActivity::nativeDecodeXMem;
            } else {
                decoder = (payload,size,stored)->{
                    check(payload.length==selected.getCompressedSize(),"real XMem payload");
                    check(size==selected.getUncompressedSize() && stored==selected.getStoredCrc32(),"real XMem metadata");
                    return new byte[(int)size];
                };
            }
            byte[] probe=a.readEntry(selected,decoder);
            check(probe.length==selected.getUncompressedSize(),"real XMem bridge");
            System.out.println("Real BFF: entries="+a.getEntryCount()+" types="+a.getCompressionCounts()
                    +" smallestXMem="+selected.getName()+" "+selected.getCompressedSize()+"->"+selected.getUncompressedSize());
        }
    }
    private static void expectIo(Throwing action,String text) throws Exception {
        try { action.run(); throw new AssertionError("expected IOException: "+text); }
        catch(IOException e){ check(e.getMessage().toLowerCase().contains(text.toLowerCase()),e.getMessage()); }
    }
    private static void check(boolean ok,String label){ if(!ok) throw new AssertionError(label); }
    private interface Throwing { void run() throws Exception; }
}
