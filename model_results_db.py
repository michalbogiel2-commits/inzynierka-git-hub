import os

import mysql.connector
from mysql.connector import Error as MySQLError


def mysql_connection_config() -> dict[str, object]:
    required = ("MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_DATABASE")
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise ValueError(
            "Brak konfiguracji MySQL: "
            + ", ".join(missing)
            + ". Ustaw te zmienne w pliku .env."
        )

    try:
        port = int(os.getenv("MYSQL_PORT", "3307"))
    except ValueError as exc:
        raise ValueError("MYSQL_PORT musi być liczbą całkowitą.") from exc

    return {
        "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
        "port": port,
        "user": os.environ["MYSQL_USER"],
        "password": os.environ["MYSQL_PASSWORD"],
        "database": os.environ["MYSQL_DATABASE"],
        "charset": "utf8mb4",
        "connection_timeout": 10,
    }


def initialize_results_database() -> None:
    connection = mysql.connector.connect(**mysql_connection_config())
    try:
        cursor = connection.cursor()
        try:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS model_results (
                    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    model VARCHAR(255) NOT NULL,
                    prompt LONGTEXT NOT NULL,
                    model_response LONGTEXT NOT NULL,
                    correct_answer LONGTEXT NOT NULL
                ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci
                """
            )
            connection.commit()
        finally:
            cursor.close()
    finally:
        connection.close()


def save_result_to_mysql(row: tuple[str, str, str, str]) -> None:
    connection = mysql.connector.connect(**mysql_connection_config())
    try:
        cursor = connection.cursor()
        try:
            cursor.execute(
                """
                INSERT INTO model_results
                    (model, prompt, model_response, correct_answer)
                VALUES (%s, %s, %s, %s)
                """,
                row,
            )
            connection.commit()
        except MySQLError:
            connection.rollback()
            raise
        finally:
            cursor.close()
    finally:
        connection.close()
