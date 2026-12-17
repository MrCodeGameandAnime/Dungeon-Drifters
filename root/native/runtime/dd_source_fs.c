#include <errno.h>
#include <stdio.h>
#include <sys/stat.h>

#include "py/builtin.h"
#include "py/reader.h"
#include "py/runtime.h"

/* Imports use the packaged source reader; gameplay files are host-owned. */
static mp_obj_t dd_builtin_open(size_t n_args, const mp_obj_t *args, mp_map_t *kwargs) {
    (void)n_args;
    (void)args;
    (void)kwargs;
    mp_raise_OSError(EACCES);
}
MP_DEFINE_CONST_FUN_OBJ_KW(mp_builtin_open_obj, 1, dd_builtin_open);

mp_import_stat_t mp_import_stat(const char *path) {
#ifdef _WIN32
    struct _stat info;
    if (_stat(path, &info) != 0) {
        return MP_IMPORT_STAT_NO_EXIST;
    }
    return (info.st_mode & _S_IFMT) == _S_IFDIR
        ? MP_IMPORT_STAT_DIR : MP_IMPORT_STAT_FILE;
#else
    struct stat info;
    if (stat(path, &info) != 0) {
        return MP_IMPORT_STAT_NO_EXIST;
    }
    return S_ISDIR(info.st_mode) ? MP_IMPORT_STAT_DIR : MP_IMPORT_STAT_FILE;
#endif
}

typedef struct {
    FILE *file;
    size_t pos;
    size_t size;
    unsigned char buffer[256];
} dd_source_reader;

static mp_uint_t source_readbyte(void *data) {
    dd_source_reader *reader = data;
    if (reader->pos == reader->size) {
        reader->size = fread(reader->buffer, 1, sizeof(reader->buffer), reader->file);
        reader->pos = 0;
        if (!reader->size) {
            return MP_READER_EOF;
        }
    }
    return reader->buffer[reader->pos++];
}

static void source_close(void *data) {
    dd_source_reader *reader = data;
    fclose(reader->file);
    m_del_obj(dd_source_reader, reader);
}

void mp_reader_new_file(mp_reader_t *reader, qstr filename) {
    dd_source_reader *source = m_new_obj(dd_source_reader);
    source->file = fopen(qstr_str(filename), "rb");
    if (!source->file) {
        m_del_obj(dd_source_reader, source);
        mp_raise_OSError_with_filename(errno, qstr_str(filename));
    }
    source->pos = 0;
    source->size = 0;
    reader->data = source;
    reader->readbyte = source_readbyte;
    reader->close = source_close;
}
