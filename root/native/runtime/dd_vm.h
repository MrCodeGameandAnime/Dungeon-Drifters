#ifndef DD_VM_H
#define DD_VM_H

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

/* One VM at a time, owned and called by the thread that opens it. */
int dd_vm_open(const char *package_root, void *stack_top, size_t heap_bytes);
/* Configure the host-owned profile file before opening a game VM. */
int dd_storage_set_path(const char *path);
/* Hold exclusive ownership of the native profile directory for the game session. */
int dd_storage_acquire_profile_lock(const char *directory);
void dd_storage_release_profile_lock(void);
int dd_vm_exec(const char *source);
int dd_vm_collect(void);
typedef struct {
    size_t heap_bytes;
    size_t used_bytes;
    size_t free_bytes;
    size_t largest_free_bytes;
    size_t stack_sample_bytes;
    unsigned long long gc_count;
    unsigned long long max_gc_us;
} dd_vm_memory;
/* Diagnostic sample; not an allocation high-water mark. */
int dd_vm_sample_memory(dd_vm_memory *sample);
enum dd_vm_status {
    DD_VM_OK = 0,
    DD_VM_ERROR = 1,
    DD_VM_BUSY = 2,
    DD_VM_NEED_SPACE = 3,
    DD_VM_NO_RESULT = 4
};
/* A successful request is executed once. Read may be repeated until it fits. */
int dd_vm_request(const char *request, size_t length);
/* The playable client uses a separate dispatcher from the N0 diagnostics. */
int dd_vm_game_request(const char *request, size_t length);
int dd_vm_read(char *output, size_t capacity, size_t *required);
void dd_vm_close(void);

#ifdef __cplusplus
}
#endif

#endif
