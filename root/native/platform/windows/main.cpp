#include "dd_vm.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int run_pipe(const char *package_root, bool sample_memory) {
    int stack_top = 0;
    if (!dd_vm_open(package_root, &stack_top, 32 * 1024 * 1024)) {
        return 1;
    }
    const size_t limit = 16 * 1024 * 1024;
    char *line = (char *)malloc(limit);
    if (!line) {
        dd_vm_close();
        return 1;
    }
    int result = 0;
    while (fgets(line, (int)limit, stdin)) {
        size_t length = strlen(line);
        if (!length || line[length - 1] != '\n') {
            result = 1;
            break;
        }
        line[--length] = '\0';
        if (length && line[length - 1] == '\r') {
            line[--length] = '\0';
        }
        if (dd_vm_request(line, length) != DD_VM_OK ||
            dd_vm_request(line, length) != DD_VM_BUSY || !dd_vm_collect()) {
            result = 1;
            break;
        }
        dd_vm_memory before = {}, after = {};
        if (sample_memory && !dd_vm_sample_memory(&before)) {
            result = 1;
            break;
        }
        size_t needed = 0;
        if (dd_vm_read(NULL, 0, &needed) != DD_VM_NEED_SPACE) {
            result = 1;
            break;
        }
        char *response = (char *)malloc(needed + 1);
        if (!response || dd_vm_read(response, needed + 1, &needed) != DD_VM_OK) {
            free(response);
            result = 1;
            break;
        }
        printf("DD_NATIVE_RESPONSE|%s\n", response);
        if (sample_memory) {
            dd_vm_collect();
            dd_vm_sample_memory(&after);
            printf("DD_NATIVE_MEMORY|%llu|%llu|%llu|%llu|%llu|%llu|%llu\n",
                (unsigned long long)before.used_bytes, (unsigned long long)after.used_bytes,
                (unsigned long long)after.free_bytes, (unsigned long long)after.largest_free_bytes,
                (unsigned long long)after.stack_sample_bytes, after.gc_count, after.max_gc_us);
        }
        fflush(stdout);
        free(response);
    }
    free(line);
    dd_vm_close();
    return result;
}

int main(int argc, char **argv) {
    if (argc == 3) {
        if (strcmp(argv[2], "--pipe") == 0) {
            return run_pipe(argv[1], false);
        }
        if (strcmp(argv[2], "--pipe-stats") == 0) {
            return run_pipe(argv[1], true);
        }
        if (strcmp(argv[2], "--oom") == 0) {
            int stack_top = 0;
            if (!dd_vm_open(argv[1], &stack_top, 65536)) {
                return 1;
            }
            bool ok = !dd_vm_exec("x = bytearray(1048576)\n");
            ok = ok && dd_vm_collect() && dd_vm_exec("assert 2 + 2 == 4\n");
            dd_vm_close();
            return ok ? 0 : 1;
        }
        int stack_top = 0;
        if (!dd_vm_open(argv[1], &stack_top, 32 * 1024 * 1024)) {
            return 1;
        }
        int ok = dd_vm_exec(argv[2]);
        dd_vm_close();
        fflush(stdout);
        return ok ? 0 : 1;
    }
    if (argc != 2) {
        fprintf(stderr, "usage: dd-native-diagnostic <package-root> [python-source]\n");
        return 2;
    }
    int stack_top = 0;
    for (int i = 0; i < 3; ++i) {
        if (!dd_vm_open(argv[1], &stack_top, 32 * 1024 * 1024)) {
            return 1;
        }
        bool ok = dd_vm_exec("import sys\nassert sys.implementation.name == 'micropython'\n");
        ok = ok && !dd_vm_exec("raise ValueError('expected diagnostic exception')\n");
        ok = ok && dd_vm_collect() && dd_vm_exec("assert 2 + 2 == 4\n");
        dd_vm_close();
        if (!ok) {
            return 1;
        }
    }
    puts("DD_NATIVE|VM_LIFECYCLE|PASS");
    return 0;
}
