from nxc.helpers.args import DisplayDefaultsNotNone


def proto_args(parser, parents):
    mysql_parser = parser.add_parser("mysql", help="own stuff using MySQL/MariaDB", parents=parents, formatter_class=DisplayDefaultsNotNone)
    mysql_parser.add_argument("--port", type=int, default=3306, help="MySQL port")
    mysql_parser.add_argument("--database", default=None, help="Target database to connect to")
    mysql_parser.add_argument("--mysql-timeout", type=int, default=5, help="Connection timeout in seconds")
    mysql_parser.add_argument("-q", "--query", metavar="QUERY", type=str, help="execute the specified query against the MySQL db")

    cgroup = mysql_parser.add_argument_group("Command Execution")
    cgroup.add_argument("--no-output", action="store_true", help="do not retrieve command output")
    cgroup.add_argument("-x", metavar="COMMAND", dest="execute", help="execute the specified command via a sys_eval UDF")
    cgroup.add_argument("--udf-path", metavar="PATH", help="path to a lib_mysqludf_sys library (.so/.dll) to deploy; overrides the bundled one")

    files_group = mysql_parser.add_argument_group("File Operations")
    files_group.add_argument("--put-file", action="append", nargs=2, metavar="FILE", help="Put a local file into remote target, ex: whoami.txt /tmp/whoami.txt")
    files_group.add_argument("--get-file", action="append", nargs=2, metavar="FILE", help="Get a remote file, ex: /tmp/whoami.txt whoami.txt")

    return parser
