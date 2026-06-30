-- Run as MySQL root on the server:
--   mysql -u root -p < scripts/setup_mysql.sql
--
-- Then set MYSQL_PASSWORD in /opt/task-manager/.env

CREATE DATABASE IF NOT EXISTS taskmanager
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'taskmanager'@'localhost' IDENTIFIED BY 'CHANGE_ME_STRONG_PASSWORD';
GRANT ALL PRIVILEGES ON taskmanager.* TO 'taskmanager'@'localhost';
FLUSH PRIVILEGES;
