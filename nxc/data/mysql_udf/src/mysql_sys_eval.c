/*
 * mysql_sys_eval - MySQL/MariaDB loadable function that runs a shell command
 * and returns its standard output. Used by NetExec's `nxc mysql -x`.
 *
 * Copyright (c) 2026, NetExec
 * SPDX-License-Identifier: BSD-2-Clause
 *
 * This is an original, minimal implementation written for NetExec so the tool
 * can ship a permissively licensed UDF instead of a third-party GPL binary.
 *
 * The function is loaded on the server with:
 *   CREATE FUNCTION sys_eval RETURNS STRING SONAME 'lib_mysqludf_sys_<arch>.<ext>';
 *
 * Loadable-function API reference:
 *   https://dev.mysql.com/doc/extending-mysql/8.4/en/adding-loadable-function.html
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <mysql.h>

#ifdef _WIN32
#  define SYS_EVAL_API __declspec(dllexport)
#  define sys_eval_popen  _popen
#  define sys_eval_pclose _pclose
#else
#  define SYS_EVAL_API
#  define sys_eval_popen  popen
#  define sys_eval_pclose pclose
#endif

/* MySQL 8.0 removed my_bool; MariaDB and MySQL < 8.0 still define it. */
#if defined(MYSQL_VERSION_ID) && MYSQL_VERSION_ID >= 80000 && !defined(MARIADB_BASE_VERSION)
typedef char my_bool;
#endif

#define SYS_EVAL_CHUNK 4096

SYS_EVAL_API my_bool sys_eval_init(UDF_INIT *initid, UDF_ARGS *args, char *message)
{
    if (args->arg_count != 1 || args->arg_type[0] != STRING_RESULT) {
        strcpy(message, "sys_eval() requires exactly one string argument");
        return 1;
    }
    initid->ptr = NULL;            /* output buffer, freed in sys_eval_deinit */
    initid->max_length = 0xFFFFFF; /* allow large command output (16 MB) */
    initid->maybe_null = 1;
    return 0;
}

SYS_EVAL_API void sys_eval_deinit(UDF_INIT *initid)
{
    free(initid->ptr);
    initid->ptr = NULL;
}

SYS_EVAL_API char *sys_eval(UDF_INIT *initid, UDF_ARGS *args, char *result,
                            unsigned long *length, char *is_null, char *error)
{
    FILE *pipe;
    char *command, *buffer = NULL, *grown;
    size_t size = 0, cap = 0, n;

    (void)result; /* output is returned through initid->ptr, not the 255-byte result buffer */

    /* args->args[0] is not guaranteed NUL-terminated, so copy and terminate it. */
    command = (char *)malloc(args->lengths[0] + 1);
    if (!command) { *error = 1; *is_null = 1; return NULL; }
    memcpy(command, args->args[0], args->lengths[0]);
    command[args->lengths[0]] = '\0';

    pipe = sys_eval_popen(command, "r");
    free(command);
    if (!pipe) { *error = 1; *is_null = 1; return NULL; }

    for (;;) {
        if (size + SYS_EVAL_CHUNK + 1 > cap) {
            cap = size + SYS_EVAL_CHUNK + 1;
            grown = (char *)realloc(buffer, cap);
            if (!grown) { free(buffer); sys_eval_pclose(pipe); *error = 1; *is_null = 1; return NULL; }
            buffer = grown;
        }
        n = fread(buffer + size, 1, SYS_EVAL_CHUNK, pipe);
        size += n;
        if (n < SYS_EVAL_CHUNK) break;
    }
    sys_eval_pclose(pipe);

    free(initid->ptr);  /* release any buffer kept from a previous call */
    initid->ptr = buffer;
    if (buffer) buffer[size] = '\0';
    *length = (unsigned long)size;
    if (size == 0) *is_null = 1;
    return buffer;
}
