# En Windows (o donde mysqlclient no compile) se usa PyMySQL como reemplazo transparente.
try:
    import MySQLdb  # noqa: F401  (mysqlclient)
except ImportError:
    try:
        import pymysql
        pymysql.install_as_MySQLdb()
    except ImportError:
        pass
