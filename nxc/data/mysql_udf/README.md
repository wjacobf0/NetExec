# MySQL/MariaDB sys_eval UDF libraries

`nxc mysql -x <command>` runs OS commands on the server through the
[lib_mysqludf_sys](https://github.com/mysqludf/lib_mysqludf_sys) `sys_eval()` UDF.

The protocol deploys a native library into the server's `plugin_dir`, creates the
`sys_eval` function from it, runs the command, and drops the function afterwards.
The library must match the server's operating system and architecture, so place the
compiled files here using these names:

| Server | Architecture | File |
| --- | --- | --- |
| Linux | 64-bit | `lib_mysqludf_sys_64.so` |
| Linux | 32-bit | `lib_mysqludf_sys_32.so` |
| Windows | 64-bit | `lib_mysqludf_sys_64.dll` |
| Windows | 32-bit | `lib_mysqludf_sys_32.dll` |

The right file is selected from `@@version_compile_os` and `@@version_compile_machine`.
Use `--udf-path /path/to/lib.so` to supply a specific library instead of these.

Requirements on the target: the account needs `FILE` and the privilege to
`CREATE FUNCTION`, and `secure_file_priv` must allow writing into `plugin_dir`.
