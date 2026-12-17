#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#include <jni.h>
#include <vulkan/vulkan.h>
#include <android/native_window_jni.h>

#if !defined(__ANDROID__)
#error "This probe must be compiled with the Android NDK."
#endif

static_assert(sizeof(void*) == 8, "Expected a 64-bit Android target.");

extern "C" __attribute__((visibility("default")))
std::uint32_t nfs2_android_probe_version() {
    return 3;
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
    report += surface_extension ? "available\n" : "unavailable\n";
    report += "VK_KHR_android_surface: ";
    report += android_surface_extension ? "available\n" : "unavailable\n";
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
            ? "available\n"
            : "unavailable\n";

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

extern "C" JNIEXPORT jstring JNICALL
Java_org_nfs2_probe_MainActivity_nativeSurfaceReport(
        JNIEnv* env, jclass, jobject java_surface) {
    if (java_surface == nullptr) {
        return env->NewStringUTF("Android Surface is null.");
    }

    ANativeWindow* window = ANativeWindow_fromSurface(env, java_surface);
    if (window == nullptr) {
        return env->NewStringUTF("ANativeWindow_fromSurface failed.");
    }

    const char* extensions[] = {
        VK_KHR_SURFACE_EXTENSION_NAME,
        VK_KHR_ANDROID_SURFACE_EXTENSION_NAME,
    };
    VkApplicationInfo app_info{};
    app_info.sType = VK_STRUCTURE_TYPE_APPLICATION_INFO;
    app_info.pApplicationName = "NFS Shift 2 Surface Probe";
    app_info.apiVersion = VK_API_VERSION_1_0;

    VkInstanceCreateInfo instance_info{};
    instance_info.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO;
    instance_info.pApplicationInfo = &app_info;
    instance_info.enabledExtensionCount = 2;
    instance_info.ppEnabledExtensionNames = extensions;

    VkInstance instance = VK_NULL_HANDLE;
    VkResult result = vkCreateInstance(&instance_info, nullptr, &instance);
    if (result != VK_SUCCESS) {
        ANativeWindow_release(window);
        char error[96]{};
        std::snprintf(error, sizeof(error), "vkCreateInstance failed: %d",
                      static_cast<int>(result));
        return env->NewStringUTF(error);
    }

    auto create_android_surface =
        reinterpret_cast<PFN_vkCreateAndroidSurfaceKHR>(
            vkGetInstanceProcAddr(instance, "vkCreateAndroidSurfaceKHR"));
    if (create_android_surface == nullptr) {
        vkDestroyInstance(instance, nullptr);
        ANativeWindow_release(window);
        return env->NewStringUTF("vkCreateAndroidSurfaceKHR entry point unavailable.");
    }

    VkAndroidSurfaceCreateInfoKHR surface_info{};
    surface_info.sType = VK_STRUCTURE_TYPE_ANDROID_SURFACE_CREATE_INFO_KHR;
    surface_info.window = window;
    VkSurfaceKHR surface = VK_NULL_HANDLE;
    result = create_android_surface(instance, &surface_info, nullptr, &surface);
    if (result != VK_SUCCESS) {
        vkDestroyInstance(instance, nullptr);
        ANativeWindow_release(window);
        char error[96]{};
        std::snprintf(error, sizeof(error), "vkCreateAndroidSurfaceKHR failed: %d",
                      static_cast<int>(result));
        return env->NewStringUTF(error);
    }

    std::string report = "VkSurfaceKHR: created successfully\n";
    std::uint32_t device_count = 0;
    result = vkEnumeratePhysicalDevices(instance, &device_count, nullptr);
    if (result != VK_SUCCESS || device_count == 0) {
        report += "No Vulkan physical devices available for present query.";
    } else {
        std::vector<VkPhysicalDevice> devices(device_count);
        result = vkEnumeratePhysicalDevices(instance, &device_count, devices.data());
        if (result != VK_SUCCESS) {
            report += "Physical-device enumeration failed.";
        } else {
            bool any_present_queue = false;
            for (std::uint32_t i = 0; i < device_count; ++i) {
                std::uint32_t queue_count = 0;
                vkGetPhysicalDeviceQueueFamilyProperties(devices[i], &queue_count, nullptr);
                std::vector<VkQueueFamilyProperties> queues(queue_count);
                vkGetPhysicalDeviceQueueFamilyProperties(
                    devices[i], &queue_count, queues.data());
                const std::uint32_t no_queue = ~std::uint32_t{0};
                std::uint32_t graphics_queue_index = no_queue;
                std::uint32_t present_queue_index = no_queue;
                for (std::uint32_t q = 0; q < queue_count; ++q) {
                    if (queues[q].queueCount == 0) {
                        continue;
                    }
                    if (graphics_queue_index == no_queue &&
                        (queues[q].queueFlags & VK_QUEUE_GRAPHICS_BIT) != 0) {
                        graphics_queue_index = q;
                    }
                    VkBool32 supported = VK_FALSE;
                    const VkResult support_result =
                        vkGetPhysicalDeviceSurfaceSupportKHR(
                            devices[i], q, surface, &supported);
                    if (support_result == VK_SUCCESS && supported == VK_TRUE &&
                        present_queue_index == no_queue) {
                        present_queue_index = q;
                    }
                }
                if (present_queue_index != no_queue) {
                    any_present_queue = true;
                }

                VkSurfaceCapabilitiesKHR capabilities{};
                const VkResult caps_result =
                    vkGetPhysicalDeviceSurfaceCapabilitiesKHR(
                        devices[i], surface, &capabilities);
                std::uint32_t format_count = 0;
                const VkResult formats_result =
                    vkGetPhysicalDeviceSurfaceFormatsKHR(
                        devices[i], surface, &format_count, nullptr);
                std::vector<VkSurfaceFormatKHR> formats;
                if (formats_result == VK_SUCCESS && format_count > 0) {
                    formats.resize(format_count);
                    const VkResult enumerate_result =
                        vkGetPhysicalDeviceSurfaceFormatsKHR(
                            devices[i], surface, &format_count, formats.data());
                    if (enumerate_result != VK_SUCCESS) {
                        formats.clear();
                    } else {
                        formats.resize(format_count);
                    }
                }

                std::uint32_t present_mode_count = 0;
                const VkResult modes_result =
                    vkGetPhysicalDeviceSurfacePresentModesKHR(
                        devices[i], surface, &present_mode_count, nullptr);
                std::vector<VkPresentModeKHR> present_modes;
                if (modes_result == VK_SUCCESS && present_mode_count > 0) {
                    present_modes.resize(present_mode_count);
                    const VkResult enumerate_result =
                        vkGetPhysicalDeviceSurfacePresentModesKHR(
                            devices[i], surface, &present_mode_count,
                            present_modes.data());
                    if (enumerate_result != VK_SUCCESS) {
                        present_modes.clear();
                    } else {
                        present_modes.resize(present_mode_count);
                    }
                }

                char line[384]{};
                std::snprintf(line, sizeof(line),
                    "Device %u graphics queue: %s; present queue: %s\n"
                    "  Surface capabilities: %s; formats: %s (%u); present modes: %s (%u)\n",
                    i + 1,
                    graphics_queue_index == no_queue ? "not found" : "available",
                    present_queue_index == no_queue ? "not found" : "available",
                    caps_result == VK_SUCCESS ? "available" : "query failed",
                    formats_result == VK_SUCCESS ? "available" : "query failed",
                    format_count,
                    modes_result == VK_SUCCESS ? "available" : "query failed",
                    present_mode_count);
                report += line;

                for (std::size_t f = 0; f < formats.size(); ++f) {
                    char format_line[128]{};
                    std::snprintf(format_line, sizeof(format_line),
                        "  Format %zu: VkFormat %d, color space %d\n",
                        f + 1, static_cast<int>(formats[f].format),
                        static_cast<int>(formats[f].colorSpace));
                    report += format_line;
                }
                for (std::size_t m = 0; m < present_modes.size(); ++m) {
                    const char* mode_name = "unknown";
                    switch (present_modes[m]) {
                        case VK_PRESENT_MODE_IMMEDIATE_KHR:
                            mode_name = "IMMEDIATE"; break;
                        case VK_PRESENT_MODE_MAILBOX_KHR:
                            mode_name = "MAILBOX"; break;
                        case VK_PRESENT_MODE_FIFO_KHR:
                            mode_name = "FIFO"; break;
                        case VK_PRESENT_MODE_FIFO_RELAXED_KHR:
                            mode_name = "FIFO_RELAXED"; break;
                        default: break;
                    }
                    char mode_line[96]{};
                    std::snprintf(mode_line, sizeof(mode_line),
                        "  Present mode %zu: %s (%d)\n",
                        m + 1, mode_name, static_cast<int>(present_modes[m]));
                    report += mode_line;
                }
                if (caps_result == VK_SUCCESS) {
                    char extent_line[320]{};
                    std::snprintf(extent_line, sizeof(extent_line),
                        "  Image count: min %u, max %u; current extent: %u x %u\n"
                        "  Image extent limits: %u x %u to %u x %u\n"
                        "  Supported usage flags: 0x%08x; transforms: 0x%08x\n"
                        "  Composite alpha flags: 0x%08x\n",
                        capabilities.minImageCount,
                        capabilities.maxImageCount,
                        capabilities.currentExtent.width,
                        capabilities.currentExtent.height,
                        capabilities.minImageExtent.width,
                        capabilities.minImageExtent.height,
                        capabilities.maxImageExtent.width,
                        capabilities.maxImageExtent.height,
                        capabilities.supportedUsageFlags,
                        capabilities.supportedTransforms,
                        capabilities.supportedCompositeAlpha);
                    report += extent_line;
                }

                VkSurfaceFormatKHR selected_format{};
                bool has_selected_format = false;
                const VkFormat preferred_formats[] = {
                    VK_FORMAT_B8G8R8A8_UNORM,
                    VK_FORMAT_R8G8B8A8_UNORM,
                    VK_FORMAT_B8G8R8A8_SRGB,
                    VK_FORMAT_R8G8B8A8_SRGB,
                };
                for (VkFormat preferred : preferred_formats) {
                    for (const auto& available : formats) {
                        if ((available.format == preferred ||
                             available.format == VK_FORMAT_UNDEFINED) &&
                            available.colorSpace ==
                                VK_COLOR_SPACE_SRGB_NONLINEAR_KHR) {
                            selected_format = available;
                            if (selected_format.format == VK_FORMAT_UNDEFINED) {
                                selected_format.format = preferred;
                            }
                            has_selected_format = true;
                            break;
                        }
                    }
                    if (has_selected_format) {
                        break;
                    }
                }
                if (!has_selected_format && !formats.empty()) {
                    selected_format = formats.front();
                    has_selected_format = true;
                }

                bool has_fifo = false;
                for (VkPresentModeKHR mode : present_modes) {
                    if (mode == VK_PRESENT_MODE_FIFO_KHR) {
                        has_fifo = true;
                        break;
                    }
                }

                if (has_selected_format) {
                    char selection_line[160]{};
                    std::snprintf(selection_line, sizeof(selection_line),
                        "  Suggested surface format: %d, color space: %d\n",
                        static_cast<int>(selected_format.format),
                        static_cast<int>(selected_format.colorSpace));
                    report += selection_line;
                } else {
                    report += "  Suggested surface format: unavailable\n";
                }
                report += has_fifo
                    ? "  FIFO present mode: available (recommended baseline)\n"
                    : "  FIFO present mode: unavailable\n";

                if (graphics_queue_index != no_queue &&
                    present_queue_index != no_queue) {
                    char queue_line[160]{};
                    std::snprintf(queue_line, sizeof(queue_line),
                        "  Suggested queue families: graphics %u, present %u\n",
                        graphics_queue_index, present_queue_index);
                    report += queue_line;
                }
                const bool color_attachment_supported =
                    caps_result == VK_SUCCESS &&
                    (capabilities.supportedUsageFlags &
                     VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT) != 0;
                report += color_attachment_supported
                    ? "  Color-attachment swapchain usage: supported\n"
                    : "  Color-attachment swapchain usage: unsupported\n";

                const bool swapchain_extension_available =
                    has_device_extension(devices[i], VK_KHR_SWAPCHAIN_EXTENSION_NAME);
                report += swapchain_extension_available
                    ? "  Swapchain device extension: available\n"
                    : "  Swapchain device extension: unavailable\n";

                const bool can_create_device =
                    graphics_queue_index != no_queue &&
                    present_queue_index != no_queue &&
                    swapchain_extension_available &&
                    has_selected_format && has_fifo &&
                    color_attachment_supported &&
                    caps_result == VK_SUCCESS &&
                    capabilities.supportedCompositeAlpha != 0;
                if (can_create_device) {
                    const float queue_priority = 1.0f;
                    std::vector<std::uint32_t> unique_queue_families = {
                        graphics_queue_index
                    };
                    if (present_queue_index != graphics_queue_index) {
                        unique_queue_families.push_back(present_queue_index);
                    }

                    std::vector<VkDeviceQueueCreateInfo> queue_infos;
                    queue_infos.reserve(unique_queue_families.size());
                    for (std::uint32_t family : unique_queue_families) {
                        VkDeviceQueueCreateInfo queue_info{};
                        queue_info.sType =
                            VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO;
                        queue_info.queueFamilyIndex = family;
                        queue_info.queueCount = 1;
                        queue_info.pQueuePriorities = &queue_priority;
                        queue_infos.push_back(queue_info);
                    }

                    const char* device_extensions[] = {
                        VK_KHR_SWAPCHAIN_EXTENSION_NAME
                    };
                    VkPhysicalDeviceFeatures device_features{};
                    VkDeviceCreateInfo device_info{};
                    device_info.sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO;
                    device_info.queueCreateInfoCount =
                        static_cast<std::uint32_t>(queue_infos.size());
                    device_info.pQueueCreateInfos = queue_infos.data();
                    device_info.enabledExtensionCount = 1;
                    device_info.ppEnabledExtensionNames = device_extensions;
                    device_info.pEnabledFeatures = &device_features;

                    VkDevice logical_device = VK_NULL_HANDLE;
                    const VkResult device_result = vkCreateDevice(
                        devices[i], &device_info, nullptr, &logical_device);
                    char device_line[128]{};
                    std::snprintf(device_line, sizeof(device_line),
                        "  Logical device creation: %d\n",
                        static_cast<int>(device_result));
                    report += device_line;
                    if (device_result == VK_SUCCESS) {
                        VkQueue graphics_queue = VK_NULL_HANDLE;
                        VkQueue present_queue = VK_NULL_HANDLE;
                        vkGetDeviceQueue(logical_device, graphics_queue_index,
                                         0, &graphics_queue);
                        vkGetDeviceQueue(logical_device, present_queue_index,
                                         0, &present_queue);
                        const bool queues_ready =
                            graphics_queue != VK_NULL_HANDLE &&
                            present_queue != VK_NULL_HANDLE;
                        report += queues_ready
                            ? "  Graphics/present queues: retrieved\n"
                            : "  Graphics/present queues: retrieval failed\n";

                        if (queues_ready) {
                            VkCompositeAlphaFlagBitsKHR composite_alpha =
                                VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR;
                            const VkCompositeAlphaFlagBitsKHR alpha_choices[] = {
                                VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR,
                                VK_COMPOSITE_ALPHA_PRE_MULTIPLIED_BIT_KHR,
                                VK_COMPOSITE_ALPHA_POST_MULTIPLIED_BIT_KHR,
                                VK_COMPOSITE_ALPHA_INHERIT_BIT_KHR,
                            };
                            for (VkCompositeAlphaFlagBitsKHR choice : alpha_choices) {
                                if ((capabilities.supportedCompositeAlpha & choice) != 0) {
                                    composite_alpha = choice;
                                    break;
                                }
                            }

                            VkExtent2D swapchain_extent =
                                capabilities.currentExtent;
                            if (swapchain_extent.width == UINT32_MAX) {
                                const std::uint32_t window_width =
                                    static_cast<std::uint32_t>(
                                        ANativeWindow_getWidth(window));
                                const std::uint32_t window_height =
                                    static_cast<std::uint32_t>(
                                        ANativeWindow_getHeight(window));
                                swapchain_extent.width =
                                    window_width < capabilities.minImageExtent.width
                                        ? capabilities.minImageExtent.width
                                        : window_width > capabilities.maxImageExtent.width
                                            ? capabilities.maxImageExtent.width
                                            : window_width;
                                swapchain_extent.height =
                                    window_height < capabilities.minImageExtent.height
                                        ? capabilities.minImageExtent.height
                                        : window_height > capabilities.maxImageExtent.height
                                            ? capabilities.maxImageExtent.height
                                            : window_height;
                            }

                            std::uint32_t requested_images =
                                capabilities.minImageCount + 1;
                            if (capabilities.maxImageCount > 0 &&
                                requested_images > capabilities.maxImageCount) {
                                requested_images = capabilities.maxImageCount;
                            }

                            VkSwapchainCreateInfoKHR swapchain_info{};
                            swapchain_info.sType =
                                VK_STRUCTURE_TYPE_SWAPCHAIN_CREATE_INFO_KHR;
                            swapchain_info.surface = surface;
                            swapchain_info.minImageCount = requested_images;
                            swapchain_info.imageFormat = selected_format.format;
                            swapchain_info.imageColorSpace =
                                selected_format.colorSpace;
                            swapchain_info.imageExtent = swapchain_extent;
                            swapchain_info.imageArrayLayers = 1;
                            swapchain_info.imageUsage =
                                VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT;
                            if (graphics_queue_index != present_queue_index) {
                                swapchain_info.imageSharingMode =
                                    VK_SHARING_MODE_CONCURRENT;
                                swapchain_info.queueFamilyIndexCount = 2;
                                const std::uint32_t family_indices[] = {
                                    graphics_queue_index, present_queue_index
                                };
                                swapchain_info.pQueueFamilyIndices = family_indices;
                                VkSwapchainKHR swapchain = VK_NULL_HANDLE;
                                VkResult swapchain_result = vkCreateSwapchainKHR(
                                    logical_device, &swapchain_info, nullptr,
                                    &swapchain);
                                char swapchain_line[160]{};
                                std::snprintf(swapchain_line,
                                    sizeof(swapchain_line),
                                    "  Swapchain creation: %d (%u x %u)\n",
                                    static_cast<int>(swapchain_result),
                                    swapchain_extent.width,
                                    swapchain_extent.height);
                                report += swapchain_line;
                                if (swapchain_result == VK_SUCCESS) {
                                    std::uint32_t swapchain_image_count = 0;
                                    swapchain_result = vkGetSwapchainImagesKHR(
                                        logical_device, swapchain,
                                        &swapchain_image_count, nullptr);
                                    char images_line[112]{};
                                    std::snprintf(images_line, sizeof(images_line),
                                        "  Swapchain images: %u (query result %d)\n",
                                        swapchain_image_count,
                                        static_cast<int>(swapchain_result));
                                    report += images_line;
                                    vkDestroySwapchainKHR(
                                        logical_device, swapchain, nullptr);
                                }
                            } else {
                                swapchain_info.imageSharingMode =
                                    VK_SHARING_MODE_EXCLUSIVE;
                                VkSwapchainKHR swapchain = VK_NULL_HANDLE;
                                VkResult swapchain_result = vkCreateSwapchainKHR(
                                    logical_device, &swapchain_info, nullptr,
                                    &swapchain);
                                char swapchain_line[160]{};
                                std::snprintf(swapchain_line,
                                    sizeof(swapchain_line),
                                    "  Swapchain creation: %d (%u x %u)\n",
                                    static_cast<int>(swapchain_result),
                                    swapchain_extent.width,
                                    swapchain_extent.height);
                                report += swapchain_line;
                                if (swapchain_result == VK_SUCCESS) {
                                    std::uint32_t swapchain_image_count = 0;
                                    swapchain_result = vkGetSwapchainImagesKHR(
                                        logical_device, swapchain,
                                        &swapchain_image_count, nullptr);
                                    char images_line[112]{};
                                    std::snprintf(images_line, sizeof(images_line),
                                        "  Swapchain images: %u (query result %d)\n",
                                        swapchain_image_count,
                                        static_cast<int>(swapchain_result));
                                    report += images_line;
                                    vkDestroySwapchainKHR(
                                        logical_device, swapchain, nullptr);
                                }
                            }
                        }
                        vkDestroyDevice(logical_device, nullptr);
                    }
                } else {
                    report += "  Logical device creation: skipped (requirements not met)\n";
                }
            }
            report += any_present_queue
                ? "Present support: available on at least one queue family."
                : "Present support: no compatible queue family found.";
        }
    }

    vkDestroySurfaceKHR(instance, surface, nullptr);
    vkDestroyInstance(instance, nullptr);
    ANativeWindow_release(window);
    return env->NewStringUTF(report.c_str());
}
