\getenv app_password LOCAL_DB_APP
CREATE ROLE verdict_app LOGIN PASSWORD :'app_password' NOSUPERUSER NOBYPASSRLS;
