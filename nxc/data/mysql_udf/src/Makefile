# Build the NetExec sys_eval UDF for MySQL/MariaDB.
#
# Linux 64-bit:  make linux64      (default)
# Linux 32-bit:  make linux32      (needs gcc multilib: gcc-multilib + libc6-dev-i386)
# Windows:       build with MSVC or MinGW, see README.md in the parent directory.
#
# Needs the MySQL/MariaDB development headers (mysql.h):
#   Debian/Ubuntu: apt install default-libmysqlclient-dev   (or libmariadb-dev)
#   RHEL/Fedora:   dnf install mariadb-connector-c-devel
#
# Built libraries are written to the parent directory, where the protocol loads them.

CC       ?= gcc
CFLAGS   ?= -O2 -fPIC -Wall
INCLUDES := $(shell mysql_config --include 2>/dev/null || mariadb_config --include 2>/dev/null)

ifeq ($(strip $(INCLUDES)),)
$(error Could not find MySQL/MariaDB headers; install default-libmysqlclient-dev or libmariadb-dev)
endif

OUT := ..

.PHONY: all linux64 linux32 clean
all: linux64

linux64: $(OUT)/lib_mysqludf_sys_64.so
linux32: $(OUT)/lib_mysqludf_sys_32.so

$(OUT)/lib_mysqludf_sys_64.so: mysql_sys_eval.c
	$(CC) -m64 $(CFLAGS) $(INCLUDES) -shared -o $@ $<

$(OUT)/lib_mysqludf_sys_32.so: mysql_sys_eval.c
	$(CC) -m32 $(CFLAGS) $(INCLUDES) -shared -o $@ $<

clean:
	rm -f $(OUT)/lib_mysqludf_sys_64.so $(OUT)/lib_mysqludf_sys_32.so
