#ifndef DD_WINDOWS_UNISTD_H
#define DD_WINDOWS_UNISTD_H

/* MicroPython's core uses POSIX ssize_t even when no POSIX I/O is enabled. */
#include <BaseTsd.h>
typedef SSIZE_T ssize_t;

#endif
