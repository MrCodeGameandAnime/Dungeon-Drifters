#include <jni.h>
#include "dd_vm.h"

extern "C" int dd_android_trace_open(const char *path);
extern "C" void dd_android_trace_close(void);
extern "C" void dd_android_trace_memory(const dd_vm_memory *sample);

extern "C" JNIEXPORT jint JNICALL
Java_org_dungeondrifters_nativeprobe_ProbeActivity_runProbe(
    JNIEnv *env, jclass, jstring package_path, jstring trace_path, jboolean soak) {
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
        if (dd_vm_open(package, &stack_top, 32 * 1024 * 1024)) {
            const char *scenario = soak ? "import device_soak\ndevice_soak.run()\n" :
                "import reference\nreference.run()\n";
            result = dd_vm_exec(scenario) ? 0 : 1;
            dd_vm_collect();
            dd_vm_memory sample;
            if (dd_vm_sample_memory(&sample)) {
                dd_android_trace_memory(&sample);
            }
            dd_vm_close();
        }
        dd_android_trace_close();
    }
    env->ReleaseStringUTFChars(trace_path, trace);
    env->ReleaseStringUTFChars(package_path, package);
    return result;
}
