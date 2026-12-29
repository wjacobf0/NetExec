import contextlib
import socket
import struct

import pymysql
from pymysql.err import OperationalError
from termcolor import colored

from nxc.connection import connection, highlight, requires_admin
from nxc.logger import NXCAdapter
from nxc.config import process_secret, host_info_colors
from nxc.protocols.mysql.mysqlexec import MySQLEXEC

CLIENT_SSL = 0x0800
ER_ACCESS_DENIED_ERROR = 1045


def read_exact(sock, n):
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise OSError("connection closed")
        buf += chunk
    return buf


def oneline(e):
    """Flatten a (possibly multi-line) exception message onto a single line"""
    return " - ".join(str(e).splitlines())


class mysql(connection):
    def __init__(self, args, db, host):
        self.protocol = "MYSQL"
        self.server_version = ""
        self.remote_version = ""
        self.admin_privs = False
        self.ssl = False
        super().__init__(args, db, host)

    def proto_logger(self):
        self.logger = NXCAdapter(extra={
            "protocol": "MYSQL",
            "host": self.host,
            "port": self.port,
            "hostname": self.hostname,
        })

    def enum_host_info(self):
        self.db.add_host(self.host, self.port, self.server_version, self.ssl)

    def print_host_info(self):
        info = f"({self.server_version})" if self.server_version else ""
        ssl_supported = colored(f"TLS-supported:{self.ssl}", host_info_colors[0] if self.ssl else host_info_colors[1], attrs=["bold"])
        self.logger.display(f"MySQL {info} ({ssl_supported})")

    def create_conn_obj(self):
        """Read the server greeting to confirm a MySQL/MariaDB server and detect TLS support.

        Reference: https://dev.mysql.com/doc/dev/mysql-server/latest/page_protocol_connection_phase_packets_protocol_handshake_v10.html
        """
        s = None
        try:
            s = socket.create_connection((self.host, self.port), timeout=self.args.mysql_timeout)
            length = struct.unpack("<I", read_exact(s, 4)[:3] + b"\x00")[0]
            body = read_exact(s, length)

            if not body:
                return False

            if body[0] == 0xFF:  # pre-auth ERROR packet (no SQL-state), e.g. host not allowed or too many connections
                code = struct.unpack("<H", body[1:3])[0]
                message = body[3:].decode(errors="replace")
                self.logger.fail(f"MySQL error {code}: {message}")
                return False

            if body[0] != 0x0A:  # only the HandshakeV10 greeting is parsed
                return False

            end = body.index(b"\x00", 1)
            self.server_version = body[1:end].decode(errors="replace")

            # server version, 4-byte thread id, 8-byte auth-plugin-data, 1-byte filler, then the lower capability flags
            offset = end + 1 + 4 + 8 + 1
            capabilities = struct.unpack("<H", body[offset:offset + 2])[0]
            self.ssl = bool(capabilities & CLIENT_SSL)
            return True
        except (OSError, struct.error, ValueError) as e:
            self.logger.debug(f"Failed to read MySQL handshake: {oneline(e)}")
            return False
        finally:
            if s is not None:
                with contextlib.suppress(OSError):
                    s.close()

    def check_if_admin(self):
        try:
            with self.conn.cursor() as cur:
                cur.execute("SELECT VERSION()")
                self.remote_version = cur.fetchone()[0]
                self.db.add_host(self.host, self.port, self.remote_version, self.ssl)
                cur.execute("SHOW GRANTS")
                for row in cur.fetchall():
                    grant = row[0].upper()
                    if "ON *.*" in grant and ("ALL PRIVILEGES" in grant or "SUPER" in grant):
                        self.admin_privs = True
                        break
        except Exception as e:
            self.logger.fail(f"Error: {oneline(e)}")

    def plaintext_login(self, username, password):
        self.username = username
        self.password = password
        self.admin_privs = False

        try:
            self.conn = pymysql.connect(
                host=self.host, port=self.port,
                user=username, password=password,
                database=self.args.database,
                connect_timeout=self.args.mysql_timeout, autocommit=True
            )
            self.check_if_admin()
        except OperationalError as e:
            if e.args and e.args[0] == ER_ACCESS_DENIED_ERROR:
                self.logger.fail(f"{username}:{process_secret(password)}")
            else:
                self.logger.fail(f"{username}:{process_secret(password)} {oneline(e)}")
            return False
        except Exception as e:
            self.logger.fail(f"{username}:{process_secret(password)} Error: {oneline(e)}")
            return False
        hosts = self.db.get_hosts(self.host)
        host = next((entry for entry in hosts if entry.port == self.port), None)
        host_id = host.id if host is not None else None
        cred_id = self.db.add_credential("plaintext", username, password)

        if host_id and cred_id:
            self.db.add_loggedin_relation(cred_id, host_id)
            if self.admin_privs:
                self.db.add_admin_user(cred_id, host_id)

        self.logger.success(
            f"{username}:{process_secret(password)} {self.mark_pwned()} "
            f"{highlight(f'MySQL {self.remote_version}')}"
        )
        return True

    @requires_admin
    def execute(self, payload=None, get_output=False):
        payload = self.args.execute if not payload and self.args.execute else payload
        if not payload:
            self.logger.fail("No command to execute specified!")
            return None

        get_output = True if not self.args.no_output else get_output
        try:
            output = MySQLEXEC(self.conn, self.logger, self.args.udf_path).execute(payload)
        except Exception as e:
            self.logger.fail(f"Execute command failed: {oneline(e)}")
            return False

        if output is None:
            return False
        self.logger.success("Executed command via sys_eval UDF")
        if get_output:
            for line in output.splitlines():
                self.logger.highlight(line.strip())
        return output

    def query(self):
        self.logger.info(f"Query to run: {self.args.query}")
        try:
            with self.conn.cursor() as cur:
                cur.execute(self.args.query)
                if cur.description is None:
                    self.logger.success(f"{cur.rowcount} row(s) affected")
                elif cur.rowcount == 0:
                    self.logger.display("Query returned no rows")
                else:
                    columns = [col[0] for col in cur.description]
                    for row in cur.fetchall():
                        self.logger.highlight("--------------------")
                        for column, value in zip(columns, row, strict=True):
                            self.logger.highlight(f"{column}:{'NULL' if value is None else value}")
        except Exception as e:
            self.logger.fail(f"Failed to execute MySQL query: {oneline(e)}")

    def get_file(self):
        for remote_path, local_path in self.args.get_file:
            try:
                with self.conn.cursor() as cur:
                    cur.execute("SELECT LOAD_FILE(%s)", (remote_path,))
                    row = cur.fetchone()
                data = row[0] if row else None
                if data is None:
                    self.logger.fail(f"Error downloading {remote_path}: file unreadable, check the FILE privilege and secure_file_priv")
                    continue
                with open(local_path, "wb") as f:
                    f.write(data if isinstance(data, bytes) else data.encode(errors="replace"))
                self.logger.success(f"Downloaded: {remote_path} -> {local_path}")
            except Exception as e:
                self.logger.fail(f"Error downloading {remote_path}: {oneline(e)}")

    def put_file(self):
        for local_path, remote_path in self.args.put_file:
            try:
                with open(local_path, "rb") as f:
                    data = f.read()
                # INTO DUMPFILE takes a literal path, so it is escaped into the statement rather than bound
                with self.conn.cursor() as cur:
                    cur.execute(f"SELECT UNHEX(%s) INTO DUMPFILE {self.conn.escape(remote_path)}", (data.hex(),))
                self.logger.success(f"Uploaded: {local_path} -> {remote_path}")
            except Exception as e:
                self.logger.fail(f"Error uploading {local_path}: {oneline(e)}")

    def disconnect(self):
        if getattr(self, "conn", None) is not None:
            with contextlib.suppress(Exception):
                self.conn.close()
