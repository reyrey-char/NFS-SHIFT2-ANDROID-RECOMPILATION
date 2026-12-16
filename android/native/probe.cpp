#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#include <jni.h>
#include <vulkan/vulkan.h>

#if !defined(__ANDROID__)
#error "This probe must be compiled with the Android NDK."
#endif

static_assert(sizeof(void*) == 8, "Expected a 64-bit Android target.");

extern "C" __attribute__((visibility("default")))
std::uint32_t nfs2_android_probe_version() {
    return 2;
}

static bool has_instance_extension(const char* wanted) {
    std::uint32_t count = 0;
    if (vkEnumerateInstanceExtensionProperties(nullptr, &count, nullptr) != VK_SUCCESS) {
        return false;
    }
    std::vector<VkExtensionProperties> extensions(count);
    if (vkEnumerateInstanceExtensionProperties(
            nullptr, &count, extensions.data()) != VK_SUCCESS) {
        return false;
    }
    for (const auto& extension : extensions) {
        if (std::strcmp(extension.extensionName, wanted) == 0) {
            return true;
        }
    }
    return false;
}

static bool has_device_extension(VkPhysicalDevice device, const char* wanted) {
    std::uint32_t count = 0;
    if (vkEnumerateDeviceExtensionProperties(device, nullptr, &count, nullptr) != VK_SUCCESS) {
        return false;
    }
    std::vector<VkExtensionProperties> extensions(count);
    if (vkEnumerateDeviceExtensionProperties(
            device, nullptr, &count, extensions.data()) != VK_SUCCESS) {
        return false;
    }
    for (const auto& extension : extensions) {
        if (std::strcmp(extension.extensionName, wanted) == 0) {
            return true;
        }
    }
    return false;
}

extern "C" __attribute__((visibility("default")))
const char* nfs2_android_probe_target() {
#if defined(__aarch64__)
    return "Android ARM64 (arm64-v8a)";
#else
    return "Android target (unexpected ABI)";
#endif
}

static std::string vulkan_report() {
    PFN_vkEnumerateInstanceVersion enumerate_version =
        reinterpret_cast<PFN_vkEnumerateInstanceVersion>(
            vkGetInstanceProcAddr(VK_NULL_HANDLE, "vkEnumerateInstanceVersion"));

    std::uint32_t loader_version = VK_API_VERSION_1_0;
    if (enumerate_version != nullptr) {
        if (enumerate_version(&loader_version) != VK_SUCCESS) {
            loader_version = VK_API_VERSION_1_0;
        }
    }

    VkApplicationInfo app_info{};
    app_info.sType = VK_STRUCTURE_TYPE_APPLICATION_INFO;
    app_info.pApplicationName = "NFS Shift 2 Android Probe";
    app_info.applicationVersion = 1;
    app_info.pEngineName = "NFS2 platform probe";
    app_info.engineVersion = 1;
    app_info.apiVersion = loader_version;

    const bool surface_extension = has_instance_extension("VK_KHR_surface");
    const bool android_surface_extension =
        has_instance_extension("VK_KHR_android_surface");
    const char* surface_extensions[] = {
        "VK_KHR_surface",
        "VK_KHR_android_surface",
    };
    const bool can_enable_android_surface =
        surface_extension && android_surface_extension;

    VkInstanceCreateInfo create_info{};
    create_info.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO;
    create_info.pApplicationInfo = &app_info;
    if (can_enable_android_surface) {
        create_info.enabledExtensionCount = 2;
        create_info.ppEnabledExtensionNames = surface_extensions;
    }

    VkInstance instance = VK_NULL_HANDLE;
    const VkResult create_result =
        vkCreateInstance(&create_info, nullptr, &instance);

    char buffer[2048]{};
    std::snprintf(
        buffer, sizeof(buffer),
        "Vulkan loader API: %u.%u.%u\n"
        "vkCreateInstance: %d\n",
        VK_VERSION_MAJOR(loader_version),
        VK_VERSION_MINOR(loader_version),
        VK_VERSION_PATCH(loader_version),
        static_cast<int>(create_result));

    std::string report(buffer);
    report += "VK_KHR_surface: ";
    report += surface_extension ? "available\\n" : "unavailable\\n";
    report += "VK_KHR_android_surface: ";
    report += android_surface_extension ? "available\\n" : "unavailable\\n";
    if (create_result != VK_SUCCESS) {
        report += "Instance creation failed; check device Vulkan support and driver.";
        return report;
    }

    std::uint32_t device_count = 0;
    const VkResult count_result =
        vkEnumeratePhysicalDevices(instance, &device_count, nullptr);

    if (count_result != VK_SUCCESS || device_count == 0) {
        report += "Physical devices: 0 or enumeration failed.";
        vkDestroyInstance(instance, nullptr);
        return report;
    }

    VkPhysicalDevice devices[8]{};
    std::uint32_t returned_count = device_count < 8 ? device_count : 8;
    const VkResult devices_result =
        vkEnumeratePhysicalDevices(instance, &returned_count, devices);

    if (devices_result != VK_SUCCESS) {
        report += "Physical-device enumeration failed.";
        vkDestroyInstance(instance, nullptr);
        return report;
    }

    char device_summary[128]{};
    std::snprintf(
        device_summary, sizeof(device_summary),
        "Physical devices: %u (showing up to 8)\n", device_count);
    report += device_summary;

    for (std::uint32_t i = 0; i < returned_count; ++i) {
        VkPhysicalDeviceProperties properties{};
        vkGetPhysicalDeviceProperties(devices[i], &properties);

        char line[512]{};
        std::snprintf(
            line, sizeof(line),
            "\nDevice %u: %s\n"
            "  Vendor ID: 0x%04x  Device ID: 0x%04x\n"
            "  API: %u.%u.%u  Driver: %u\n",
            i + 1,
            properties.deviceName,
            properties.vendorID,
            properties.deviceID,
            VK_VERSION_MAJOR(properties.apiVersion),
            VK_VERSION_MINOR(properties.apiVersion),
            VK_VERSION_PATCH(properties.apiVersion),
            properties.driverVersion);
        report += line;
        report += "  VK_KHR_swapchain: ";
        report += has_device_extension(devices[i], "VK_KHR_swapchain")
            ? "available\\n"
            : "unavailable\\n";

        std::uint32_t queue_count = 0;
        vkGetPhysicalDeviceQueueFamilyProperties(
            devices[i], &queue_count, nullptr);
        VkQueueFamilyProperties queues[16]{};
        const std::uint32_t shown_queues = queue_count < 16 ? queue_count : 16;
        if (shown_queues > 0) {
            std::uint32_t queue_capacity = shown_queues;
            vkGetPhysicalDeviceQueueFamilyProperties(
                devices[i], &queue_capacity, queues);
        }

        bool graphics_queue = false;
        for (std::uint32_t q = 0; q < shown_queues; ++q) {
            if (queues[q].queueCount > 0 &&
                (queues[q].queueFlags & VK_QUEUE_GRAPHICS_BIT) != 0) {
                graphics_queue = true;
                break;
            }
        }
        report += graphics_queue
            ? "  Graphics queue: available\n"
            : "  Graphics queue: not found in inspected families\n";
    }

    vkDestroyInstance(instance, nullptr);
    return report;
}

extern "C" JNIEXPORT jstring JNICALL
Java_org_nfs2_probe_MainActivity_nativeTarget(JNIEnv* env, jclass) {
    return env->NewStringUTF(nfs2_android_probe_target());
}

extern "C" JNIEXPORT jstring JNICALL
Java_org_nfs2_probe_MainActivity_nativeVulkanReport(JNIEnv* env, jclass) {
    const std::string report = vulkan_report();
    return env->NewStringUTF(report.c_str());
}
