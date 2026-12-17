#include <jni.h>
#include "dd_vm.h"
#include <stdlib.h>
#include <string.h>

extern "C" int dd_android_trace_open(const char *path);
extern "C" void dd_android_trace_close(void);
extern "C" void dd_android_trace_memory(const dd_vm_memory *sample);
extern "C" void dd_android_trace_stage(const char *stage);
extern "C" void dd_android_trace_response(const char *response);

static int request_and_trace(const char *request, size_t length) {
    if (dd_vm_request(request, length) != DD_VM_OK || !dd_vm_collect()) {
        return 0;
    }
    size_t required = 0;
    if (dd_vm_read(NULL, 0, &required) != DD_VM_NEED_SPACE || required > 16 * 1024 * 1024) {
        return 0;
    }
    char *response = (char *)malloc(required + 1);
    if (!response) {
        return 0;
    }
    int ok = dd_vm_read(response, required + 1, &required) == DD_VM_OK;
    if (ok) {
        dd_android_trace_response(response);
    }
    free(response);
    return ok;
}

static int restore_and_trace(const char *request, size_t length) {
    const char *followups[] = {
        "{\"version\":1,\"id\":2,\"op\":\"inspect\"}",
        "{\"version\":1,\"id\":3,\"op\":\"view\"}",
        "{\"version\":1,\"id\":4,\"op\":\"enter\"}",
    };
    if (!request_and_trace(request, length)) {
        return 0;
    }
    for (const char *next : followups) {
        if (!request_and_trace(next, strlen(next))) {
            return 0;
        }
    }
    return 1;
}

static int test_missing_module() {
    return dd_vm_exec(
        "import sys\n"
        "saved_path = list(sys.path)\n"
        "sys.path[:] = []\n"
        "missing = False\n"
        "try:\n"
        "    import dd_native_bridge\n"
        "except ImportError:\n"
        "    missing = True\n"
        "finally:\n"
        "    sys.path[:] = saved_path\n"
        "assert missing\n"
        "import dd_native_bridge\n"
        "print('DD_NATIVE|MISSING_IMPORT|PASS')\n");
}

extern "C" JNIEXPORT jint JNICALL
Java_org_dungeondrifters_nativeprobe_ProbeActivity_runProbe(
    JNIEnv *env, jclass, jstring package_path, jstring trace_path, jboolean soak,
    jboolean settlement, jboolean missing_module, jboolean extended, jstring restore_request) {
    const char *package = env->GetStringUTFChars(package_path, nullptr);
    if (!package) {
        return 1;
    }
    const char *trace = env->GetStringUTFChars(trace_path, nullptr);
    if (!trace) {
        env->ReleaseStringUTFChars(package_path, package);
        return 1;
    }
    int result = 1;
    int stack_top = 0;
    if (dd_android_trace_open(trace)) {
        dd_android_trace_stage("VM_OPEN_BEGIN");
        if (dd_vm_open(package, &stack_top, 32 * 1024 * 1024)) {
            dd_android_trace_stage("VM_OPEN_OK");
            dd_android_trace_stage("SCENARIO_BEGIN");
            if (missing_module) {
                result = test_missing_module() ? 0 : 1;
            } else if (restore_request) {
                const char *request = env->GetStringUTFChars(restore_request, nullptr);
                if (request) {
                    size_t length = (size_t)env->GetStringUTFLength(restore_request);
                    if (extended) {
                        result = request_and_trace(request, length) && dd_vm_exec(
                            "import extended_stress\nextended_stress.run()\n") ? 0 : 1;
                    } else if (settlement) {
                        result = request_and_trace(request, length) && dd_vm_exec(
                            "import settlement_recovery\nsettlement_recovery.run()\n") ? 0 : 1;
                    } else {
                        result = restore_and_trace(request, length) ? 0 : 1;
                    }
                    env->ReleaseStringUTFChars(restore_request, request);
                }
            } else {
                const char *scenario = soak ? "import device_soak\ndevice_soak.run()\n" :
                    "import reference\nreference.run()\n";
                result = dd_vm_exec(scenario) ? 0 : 1;
            }
            dd_android_trace_stage(result == 0 ? "SCENARIO_OK" : "SCENARIO_FAILED");
            dd_vm_collect();
            dd_vm_memory sample;
            if (dd_vm_sample_memory(&sample)) {
                dd_android_trace_memory(&sample);
            }
            dd_vm_close();
            dd_android_trace_stage("VM_CLOSED");
        } else {
            dd_android_trace_stage("VM_OPEN_FAILED");
        }
        dd_android_trace_close();
    }
    env->ReleaseStringUTFChars(trace_path, trace);
    env->ReleaseStringUTFChars(package_path, package);
    return result;
}
