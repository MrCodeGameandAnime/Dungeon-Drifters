#include "dd_vm.h"

#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    if (argc != 4 || !dd_storage_set_path(argv[2])) {
        fprintf(stderr, "usage: dd-native-game-check <package> <test-profile> <script>\n");
        return 2;
    }
    FILE *file = fopen(argv[3], "rb");
    if (!file || fseek(file, 0, SEEK_END)) { if (file) fclose(file); return 2; }
    long size = ftell(file);
    if (size < 0 || size > 1024 * 1024 || fseek(file, 0, SEEK_SET)) { fclose(file); return 2; }
    char *source = malloc((size_t)size + 1);
    if (!source || fread(source, 1, (size_t)size, file) != (size_t)size) {
        free(source); fclose(file); return 2;
    }
    fclose(file);
    source[size] = '\0';
    int stack_top = 0;
    int ok = dd_vm_open(argv[1], &stack_top, 32 * 1024 * 1024) && dd_vm_exec(source);
    free(source);
    dd_vm_memory memory;
    if (ok && dd_vm_collect() && dd_vm_sample_memory(&memory)) {
        printf("DD_NATIVE|GAME_PORTABLE|PASS|used=%llu|largest_free=%llu\n",
            (unsigned long long)memory.used_bytes, (unsigned long long)memory.largest_free_bytes);
    }
    dd_vm_close();
    return ok ? 0 : 1;
}
