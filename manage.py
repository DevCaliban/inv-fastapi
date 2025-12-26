#!/usr/bin/env python3
"""
Investment App Management Script
================================
Unified management script for the investment application.

Usage:
    python manage.py <command> [options]

Commands:
    runserver       - Start development server
    migrate         - Run database migrations
    seed            - Seed database with initial data
    createsuperuser - Create admin user
    shell           - Open interactive Python shell
    calculate       - Manually calculate earnings
    backup          - Backup database
    restore         - Restore database from backup
    check           - Check system configuration
    deploy          - Prepare for deployment
"""

import os
import sys
import asyncio
import shutil
from datetime import datetime
from pathlib import Path

# Add project to path
sys.path.insert(0, str(Path(__file__).parent))

from app.core.config import settings, BASE_DIR


def print_header(text: str):
    print(f"\n{'='*50}")
    print(f"  {text}")
    print(f"{'='*50}\n")


def print_success(text: str):
    print(f"✓ {text}")


def print_error(text: str):
    print(f"✗ {text}")


def print_info(text: str):
    print(f"ℹ {text}")


# ==================== COMMANDS ====================

def cmd_runserver(host: str = "0.0.0.0", port: int = 8000, reload: bool = True):
    """Start the development server"""
    print_header("Starting Development Server")
    
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=reload
    )


def cmd_migrate():
    """Initialize/migrate database"""
    print_header("Database Migration")
    
    async def run_migration():
        from app.database import init_db
        from app.core.config import settings
        
        # Ensure data directory exists
        data_dir = Path(settings.DATABASE_PATH).parent
        data_dir.mkdir(parents=True, exist_ok=True)
        
        print_info(f"Database path: {settings.DATABASE_PATH}")
        
        await init_db()
        print_success("Database tables created successfully!")
    
    asyncio.run(run_migration())


def cmd_seed():
    """Seed database with initial data"""
    print_header("Seeding Database")
    
    async def run_seed():
        from app.seeds.seed import seed_database
        await seed_database()
    
    asyncio.run(run_seed())


def cmd_createsuperuser():
    """Create a superuser interactively"""
    print_header("Create Super Admin User")
    
    async def create_user():
        from app.database import AsyncSessionLocal
        from app.models import User, Wallet, UserRole
        from app.core.security import get_password_hash
        from app.services import UserService
        from sqlalchemy import select
        
        email = input("Email: ").strip()
        username = input("Username: ").strip()
        password = input("Password: ").strip()
        full_name = input("Full Name (optional): ").strip() or None
        
        async with AsyncSessionLocal() as db:
            # Check if exists
            result = await db.execute(
                select(User).where(
                    (User.email == email) | (User.username == username)
                )
            )
            if result.scalar_one_or_none():
                print_error("User with this email or username already exists!")
                return
            
            user = User(
                email=email,
                username=username,
                hashed_password=get_password_hash(password),
                full_name=full_name,
                role=UserRole.SUPER_ADMIN,
                is_active=True,
                is_verified=True,
                referral_code=UserService.generate_referral_code()
            )
            db.add(user)
            await db.flush()
            
            wallet = Wallet(user_id=user.id)
            db.add(wallet)
            
            await db.commit()
            print_success(f"Super admin '{username}' created successfully!")
    
    asyncio.run(create_user())


def cmd_shell():
    """Open interactive Python shell with app context"""
    print_header("Interactive Shell")
    print_info("Available imports: db, User, Wallet, Investment, etc.")
    
    import code
    
    # Import commonly used modules
    from app.database import AsyncSessionLocal, SyncSessionLocal
    from app.models import (
        User, Wallet, Investment, InvestmentPlan, 
        CryptoWallet, Deposit, Withdrawal, Stock, Transaction
    )
    from app.services import (
        UserService, WalletService, InvestmentService,
        DepositService, WithdrawalService
    )
    from app.core.config import settings
    
    # Create sync session for shell
    db = SyncSessionLocal()
    
    local_vars = {
        'db': db,
        'settings': settings,
        'User': User,
        'Wallet': Wallet,
        'Investment': Investment,
        'InvestmentPlan': InvestmentPlan,
        'CryptoWallet': CryptoWallet,
        'Deposit': Deposit,
        'Withdrawal': Withdrawal,
        'Stock': Stock,
        'Transaction': Transaction,
        'UserService': UserService,
        'WalletService': WalletService,
        'InvestmentService': InvestmentService,
    }
    
    code.interact(local=local_vars)
    db.close()


def cmd_calculate():
    """Manually trigger earnings calculation"""
    print_header("Calculating Investment Earnings")
    
    async def calculate():
        from app.database import AsyncSessionLocal
        from app.services import InvestmentService
        
        async with AsyncSessionLocal() as db:
            processed = await InvestmentService.calculate_and_credit_earnings(db)
            print_success(f"Processed {processed} investments")
    
    asyncio.run(calculate())


def cmd_backup():
    """Backup the SQLite database"""
    print_header("Database Backup")
    
    db_path = Path(settings.DATABASE_PATH)
    if not db_path.exists():
        print_error("Database file not found!")
        return
    
    backup_dir = BASE_DIR / "backups"
    backup_dir.mkdir(exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = backup_dir / f"investment_backup_{timestamp}.db"
    
    shutil.copy2(db_path, backup_path)
    print_success(f"Backup created: {backup_path}")
    
    # List recent backups
    backups = sorted(backup_dir.glob("*.db"), reverse=True)[:5]
    print_info("Recent backups:")
    for b in backups:
        size = b.stat().st_size / 1024
        print(f"  - {b.name} ({size:.1f} KB)")


def cmd_restore(backup_file: str = None):
    """Restore database from backup"""
    print_header("Database Restore")
    
    backup_dir = BASE_DIR / "backups"
    
    if not backup_file:
        # List available backups
        backups = sorted(backup_dir.glob("*.db"), reverse=True)
        if not backups:
            print_error("No backups found!")
            return
        
        print_info("Available backups:")
        for i, b in enumerate(backups):
            size = b.stat().st_size / 1024
            print(f"  [{i+1}] {b.name} ({size:.1f} KB)")
        
        choice = input("\nSelect backup number (or 'q' to quit): ").strip()
        if choice.lower() == 'q':
            return
        
        try:
            backup_path = backups[int(choice) - 1]
        except (ValueError, IndexError):
            print_error("Invalid selection!")
            return
    else:
        backup_path = Path(backup_file)
        if not backup_path.exists():
            backup_path = backup_dir / backup_file
        if not backup_path.exists():
            print_error(f"Backup file not found: {backup_file}")
            return
    
    confirm = input(f"Restore from {backup_path.name}? This will overwrite current database! (yes/no): ")
    if confirm.lower() != 'yes':
        print_info("Restore cancelled.")
        return
    
    db_path = Path(settings.DATABASE_PATH)
    shutil.copy2(backup_path, db_path)
    print_success(f"Database restored from {backup_path.name}")


def cmd_check():
    """Check system configuration"""
    print_header("System Check")
    
    checks = []
    
    # Check Python version
    py_version = sys.version_info
    if py_version >= (3, 9):
        checks.append(("Python version", True, f"{py_version.major}.{py_version.minor}.{py_version.micro}"))
    else:
        checks.append(("Python version", False, f"Requires 3.9+, found {py_version.major}.{py_version.minor}"))
    
    # Check database
    db_path = Path(settings.DATABASE_PATH)
    if db_path.exists():
        size = db_path.stat().st_size / 1024
        checks.append(("Database", True, f"Exists ({size:.1f} KB)"))
    else:
        checks.append(("Database", False, "Not found - run 'python manage.py migrate'"))
    
    # Check data directory
    data_dir = db_path.parent
    if data_dir.exists() and os.access(data_dir, os.W_OK):
        checks.append(("Data directory", True, str(data_dir)))
    else:
        checks.append(("Data directory", False, "Not writable"))
    
    # Check environment
    env_file = BASE_DIR / ".env"
    if env_file.exists():
        checks.append((".env file", True, "Found"))
    else:
        checks.append((".env file", False, "Missing - copy from .env.example"))
    
    # Check dependencies
    try:
        import fastapi
        import sqlalchemy
        import uvicorn
        checks.append(("Dependencies", True, "All installed"))
    except ImportError as e:
        checks.append(("Dependencies", False, f"Missing: {e.name}"))
    
    # Print results
    for name, ok, detail in checks:
        status = "✓" if ok else "✗"
        print(f"  {status} {name}: {detail}")
    
    # Overall status
    all_ok = all(c[1] for c in checks)
    print()
    if all_ok:
        print_success("All checks passed!")
    else:
        print_error("Some checks failed. Please fix the issues above.")


def cmd_deploy():
    """Prepare application for shared hosting deployment"""
    print_header("Deployment Preparation")
    
    # Create necessary directories
    dirs = ['data', 'backups', 'logs', 'static']
    for d in dirs:
        path = BASE_DIR / d
        path.mkdir(exist_ok=True)
        print_success(f"Created directory: {d}/")
    
    # Create .htaccess for Apache (common on shared hosting)
    htaccess_content = """
# Redirect all requests to the WSGI app
RewriteEngine On
RewriteCond %{REQUEST_FILENAME} !-f
RewriteCond %{REQUEST_FILENAME} !-d
RewriteRule ^(.*)$ /passenger_wsgi.py/$1 [L]

# Deny access to sensitive files
<FilesMatch "\\.(env|db|sqlite|py|pyc)$">
    Order Allow,Deny
    Deny from all
</FilesMatch>

# Allow access to static files
<Directory "static">
    Order Allow,Deny
    Allow from all
</Directory>
"""
    
    htaccess_path = BASE_DIR / "public" / ".htaccess"
    htaccess_path.parent.mkdir(exist_ok=True)
    htaccess_path.write_text(htaccess_content.strip())
    print_success("Created public/.htaccess")
    
    # Create passenger_wsgi.py for Passenger (cPanel)
    passenger_content = '''#!/usr/bin/env python3
"""
Passenger WSGI Entry Point for Shared Hosting (cPanel)
"""
import sys
import os

# Add application to path
INTERP = os.path.expanduser("~/venv/bin/python")
if sys.executable != INTERP:
    os.execl(INTERP, INTERP, *sys.argv)

sys.path.insert(0, os.path.dirname(__file__))

from app.main import app

# For Passenger
application = app
'''
    
    passenger_path = BASE_DIR / "passenger_wsgi.py"
    passenger_path.write_text(passenger_content.strip())
    print_success("Created passenger_wsgi.py")
    
    # Create wsgi.py for other WSGI servers
    wsgi_content = '''#!/usr/bin/env python3
"""
WSGI Entry Point
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from app.main import app

# For Gunicorn: gunicorn -w 2 -k uvicorn.workers.UvicornWorker wsgi:app
application = app
'''
    
    wsgi_path = BASE_DIR / "wsgi.py"
    wsgi_path.write_text(wsgi_content.strip())
    print_success("Created wsgi.py")
    
    # Create startup script
    startup_content = '''#!/bin/bash
# Startup script for shared hosting

# Activate virtual environment if exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# Run migrations
python manage.py migrate

# Seed database if empty
python manage.py seed

echo "Setup complete! Start the server with:"
echo "  python manage.py runserver"
echo ""
echo "Or for production with Gunicorn:"
echo "  gunicorn -w 2 -k uvicorn.workers.UvicornWorker wsgi:app"
'''
    
    startup_path = BASE_DIR / "setup.sh"
    startup_path.write_text(startup_content.strip())
    os.chmod(startup_path, 0o755)
    print_success("Created setup.sh")
    
    # Check if .env exists
    env_example = BASE_DIR / ".env.example"
    env_file = BASE_DIR / ".env"
    if not env_file.exists() and env_example.exists():
        shutil.copy(env_example, env_file)
        print_success("Created .env from .env.example")
    
    print()
    print_info("Deployment files created!")
    print_info("Next steps for shared hosting:")
    print("  1. Upload files to your hosting")
    print("  2. Create virtual environment: python3 -m venv venv")
    print("  3. Activate: source venv/bin/activate")
    print("  4. Install deps: pip install -r requirements.txt")
    print("  5. Run setup: bash setup.sh")
    print("  6. Configure your hosting to point to passenger_wsgi.py")


def cmd_status():
    """Show application status"""
    print_header("Application Status")
    
    async def show_status():
        from app.database import AsyncSessionLocal
        from app.models import User, Investment, Deposit, Withdrawal, Stock
        from sqlalchemy import select, func
        
        async with AsyncSessionLocal() as db:
            # Count records
            users = (await db.execute(select(func.count(User.id)))).scalar() or 0
            investments = (await db.execute(select(func.count(Investment.id)))).scalar() or 0
            deposits = (await db.execute(select(func.count(Deposit.id)))).scalar() or 0
            withdrawals = (await db.execute(select(func.count(Withdrawal.id)))).scalar() or 0
            stocks = (await db.execute(select(func.count(Stock.id)))).scalar() or 0
            
            print(f"  Users:       {users}")
            print(f"  Investments: {investments}")
            print(f"  Deposits:    {deposits}")
            print(f"  Withdrawals: {withdrawals}")
            print(f"  Stocks:      {stocks}")
    
    try:
        asyncio.run(show_status())
    except Exception as e:
        print_error(f"Could not fetch status: {e}")
        print_info("Make sure database is initialized with 'python manage.py migrate'")


def cmd_help():
    """Show help"""
    print(__doc__)


# ==================== MAIN ====================

COMMANDS = {
    'runserver': cmd_runserver,
    'run': cmd_runserver,
    'migrate': cmd_migrate,
    'seed': cmd_seed,
    'createsuperuser': cmd_createsuperuser,
    'shell': cmd_shell,
    'calculate': cmd_calculate,
    'backup': cmd_backup,
    'restore': cmd_restore,
    'check': cmd_check,
    'deploy': cmd_deploy,
    'status': cmd_status,
    'help': cmd_help,
}


def main():
    if len(sys.argv) < 2:
        cmd_help()
        sys.exit(0)
    
    command = sys.argv[1].lower()
    args = sys.argv[2:]
    
    if command not in COMMANDS:
        print_error(f"Unknown command: {command}")
        print_info(f"Available commands: {', '.join(COMMANDS.keys())}")
        sys.exit(1)
    
    try:
        # Parse arguments
        kwargs = {}
        for arg in args:
            if '=' in arg:
                key, value = arg.split('=', 1)
                # Convert types
                if value.lower() == 'true':
                    value = True
                elif value.lower() == 'false':
                    value = False
                elif value.isdigit():
                    value = int(value)
                kwargs[key.lstrip('-')] = value
            else:
                kwargs[arg.lstrip('-')] = True
        
        COMMANDS[command](**kwargs) if kwargs else COMMANDS[command]()
    except KeyboardInterrupt:
        print("\nOperation cancelled.")
    except Exception as e:
        print_error(f"Error: {e}")
        if settings.DEBUG:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()