# MySQL/MariaDB sys_eval UDF libraries

`nxc mysql -x <command>` runs OS commands on the server through a `sys_eval()`
loadable function (UDF). NetExec deploys a native library into the server's
`plugin_dir`, creates the `sys_eval` function from it, runs the command, and
drops the function afterwards.

The library must match the server's operating system and architecture, so the
compiled files use these names:

| Server | Architecture | File |
| --- | --- | --- |
| Linux | 64-bit | `lib_mysqludf_sys_64.so` |
| Linux | 32-bit | `lib_mysqludf_sys_32.so` |
| Windows | 64-bit | `lib_mysqludf_sys_64.dll` |
| Windows | 32-bit | `lib_mysqludf_sys_32.dll` |

The right file is selected from `@@version_compile_os` and
`@@version_compile_machine`. Use `--udf-path /path/to/lib.so` to supply a
specific library instead of the bundled ones.

Requirements on the target: the account needs `FILE` and the privilege to
`CREATE FUNCTION`, and `secure_file_priv` must allow writing into `plugin_dir`.

## Source and license

The UDF is NetExec's own implementation in [`src/mysql_sys_eval.c`](src/mysql_sys_eval.c),
licensed under BSD-2-Clause like the rest of NetExec. It is not derived from the
GPL `lib_mysqludf_sys` project; the file names are kept only so the selection
logic and existing muscle memory stay the same.

## Building

The four libraries are produced from the source above; they are not generated at
install time. Place the built files in this directory under the names in the
table.

Linux (from this `src/` directory):

```bash
# headers: apt install default-libmysqlclient-dev   (or libmariadb-dev)
make linux64          # -> ../lib_mysqludf_sys_64.so
make linux32          # 32-bit, needs gcc-multilib
```

Windows (Developer Command Prompt, MSVC), against the MySQL/MariaDB headers:

```bat
cl /LD /O2 /I "C:\path\to\mysql\include" src\mysql_sys_eval.c /Fe:lib_mysqludf_sys_64.dll
```

A UDF runs inside the database server process, so build and test each library
against a real MySQL/MariaDB of the matching platform before relying on it.
