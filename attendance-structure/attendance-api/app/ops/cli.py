import subprocess
import os
import sys
from datetime import datetime

CONTAINER_NAME = "attend_pg"

def backup_database():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"backup_{timestamp}.sql"
    print(f"Backing up database to {filename}...")
    
    try:
        with open(filename, "w", encoding="utf-8") as f:
            process = subprocess.Popen(
                ["docker", "exec", "-t", CONTAINER_NAME, "pg_dump", "-U", "postgres", "-d", "attendance"],
                stdout=f, stderr=subprocess.PIPE
            )
            _, stderr = process.communicate()
            if process.returncode != 0:
                raise Exception(stderr.decode())
        print(f"Backup successful! File saved: {filename}")
    except Exception as e:
        print(f"Backup failed: {e}")

def reset_demo():
    print("Wiping test data and re-seeding database...")
    try:
        # 1. Drop Schema
        subprocess.run(["docker", "exec", "-t", CONTAINER_NAME, "psql", "-U", "postgres", "-d", "attendance", "-c", "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"], check=True)
        print("Database cleared.")
        
        # 2. Migrations
        subprocess.run(["alembic", "upgrade", "head"], check=True)
        print("Migrations applied.")
        
        # 3. Seed Data
        subprocess.run([sys.executable, "-m", "app.db.seed"], check=True)
        print("Seed data inserted. Database is fresh and ready!")
    except Exception as e:
        print(f"Reset failed: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python -m app.ops.cli [backup|reset]")
    elif sys.argv[1] == "backup":
        backup_database()
    elif sys.argv[1] == "reset":
        reset_demo()
    else:
        print("Invalid command. Use 'backup' or 'reset'.")