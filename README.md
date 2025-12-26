# Investment Company Application

A comprehensive investment platform backend built with FastAPI, SQLAlchemy, and SQLAdmin.
**Optimized for shared hosting deployment with SQLite database.**

## Features

### User Features
- **User Authentication**: Register, login, JWT-based authentication
- **Wallet System**: Deposit, withdraw, and track balance
- **Investment Plans**: 4 tiered investment plans with automatic earnings
- **Stock Trading**: Buy and sell admin-created stocks
- **Referral System**: Earn bonuses when referrals invest
- **Transaction History**: Complete transaction tracking

### Admin Features
- **SQLAdmin Dashboard**: Full admin panel at `/admin`
- **User Management**: View, edit, activate/deactivate users
- **Investment Plans**: Create and manage up to 4 investment plans
- **Crypto Wallets**: Configure deposit addresses (Symbol, Network, Address)
- **Deposit Management**: Confirm or reject pending deposits
- **Withdrawal Management**: Process user withdrawals
- **Stock Management**: Create and manage tradeable stocks
- **Automatic Earnings**: Background scheduler calculates earnings hourly

## Tech Stack

- **Framework**: FastAPI
- **Database**: SQLite (portable, no server needed)
- **Admin Panel**: SQLAdmin
- **Authentication**: JWT (python-jose)
- **Background Tasks**: APScheduler
- **WSGI**: Gunicorn (for production)

## Project Structure

```
investment_app/
├── manage.py               # Management script (run commands)
├── wsgi.py                 # WSGI entry point
├── passenger_wsgi.py       # Passenger entry (cPanel)
├── requirements.txt
├── .env.example
├── data/                   # SQLite database directory
│   └── investment.db
├── backups/                # Database backups
├── app/
│   ├── main.py             # FastAPI application
│   ├── core/
│   │   ├── config.py       # Settings
│   │   └── security.py     # Auth utilities
│   ├── database/
│   │   └── connection.py   # SQLite setup
│   ├── models/
│   │   └── models.py       # SQLAlchemy models
│   ├── schemas/
│   │   └── schemas.py      # Pydantic schemas
│   ├── services/           # Business logic
│   ├── api/
│   │   └── routes/         # API endpoints
│   ├── admin/
│   │   └── admin.py        # SQLAdmin config
│   ├── scheduler/
│   │   └── scheduler.py    # Background tasks
│   └── seeds/
│       └── seed.py         # Initial data
└── alembic/                # Migrations
```

## Management Commands

All commands are run via `manage.py`:

```bash
# Show all commands
python manage.py help

# Start development server
python manage.py runserver

# Initialize database
python manage.py migrate

# Seed with initial data
python manage.py seed

# Create admin user
python manage.py createsuperuser

# Check system status
python manage.py check

# View app statistics
python manage.py status

# Backup database
python manage.py backup

# Restore from backup
python manage.py restore

# Calculate earnings manually
python manage.py calculate

# Prepare for deployment
python manage.py deploy

# Open Python shell
python manage.py shell
```

## Quick Start (Local Development)

```bash
# 1. Create virtual environment
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# or: venv\Scripts\activate  # Windows

# 2. Install dependencies
pip install -r requirements.txt

# 3. Copy environment file
cp .env.example .env
# Edit .env with your settings

# 4. Initialize database
python manage.py migrate

# 5. Seed initial data
python manage.py seed

# 6. Run server
python manage.py runserver
```

Access:
- **API Docs**: http://localhost:8000/docs
- **Admin Panel**: http://localhost:8000/admin
- **Default Login**: admin / admin123

## Shared Hosting Deployment

### For cPanel / Shared Hosting

1. **Upload files** to your hosting (via FTP or File Manager)

2. **Setup Python environment**:
```bash
# SSH into your hosting
cd ~/public_html/your-app

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

3. **Prepare for deployment**:
```bash
python manage.py deploy
```

4. **Initialize database**:
```bash
python manage.py migrate
python manage.py seed
```

5. **Configure your hosting** to use Python:
   - In cPanel: Setup Python App or Passenger
   - Point to `passenger_wsgi.py`
   - Set Python version to 3.9+

6. **Set environment variables** in cPanel or `.env` file:
   - `SECRET_KEY` - Random secure string
   - `JWT_SECRET_KEY` - Different random string
   - `ADMIN_PASSWORD` - Secure admin password

### Deployment Files Created

Running `python manage.py deploy` creates:

- `passenger_wsgi.py` - Entry point for Passenger (cPanel)
- `wsgi.py` - Standard WSGI entry point
- `public/.htaccess` - Apache configuration
- `setup.sh` - Quick setup script
- Required directories: `data/`, `backups/`, `logs/`

### Running with Gunicorn

For VPS or dedicated hosting:

```bash
# Production mode
gunicorn -w 2 -k uvicorn.workers.UvicornWorker wsgi:app --bind 0.0.0.0:8000

# With systemd service
sudo nano /etc/systemd/system/investment.service
```

Example systemd service:
```ini
[Unit]
Description=Investment API
After=network.target

[Service]
User=www-data
WorkingDirectory=/var/www/investment
ExecStart=/var/www/investment/venv/bin/gunicorn -w 2 -k uvicorn.workers.UvicornWorker wsgi:app
Restart=always

[Install]
WantedBy=multi-user.target
```

## Automatic Earnings Calculation

Earnings are calculated automatically when the server is running:
- Default interval: Every 1 hour
- Configure via `EARNINGS_CALCULATION_INTERVAL` in `.env`

For shared hosting where background tasks may not persist:
1. Setup a **cron job** to call the API:
```bash
# Every hour
0 * * * * curl -X POST https://yourdomain.com/api/v1/admin/calculate-earnings -H "Authorization: Bearer YOUR_TOKEN"
```

2. Or run manually:
```bash
python manage.py calculate
```

## API Endpoints

### Authentication
- `POST /api/v1/auth/register` - Register
- `POST /api/v1/auth/login` - Login
- `POST /api/v1/auth/refresh` - Refresh token

### Users
- `GET /api/v1/users/profile` - Get profile
- `GET /api/v1/users/wallet` - Get wallet
- `GET /api/v1/users/dashboard` - Dashboard data
- `GET /api/v1/users/transactions` - Transactions

### Investments
- `GET /api/v1/investments/plans` - List plans
- `POST /api/v1/investments` - Create investment
- `GET /api/v1/investments` - User investments

### Deposits
- `GET /api/v1/deposits/crypto-wallets` - Deposit addresses
- `POST /api/v1/deposits` - Create deposit
- `GET /api/v1/deposits` - User deposits

### Withdrawals
- `POST /api/v1/withdrawals/wallets` - Add wallet
- `POST /api/v1/withdrawals` - Request withdrawal
- `GET /api/v1/withdrawals` - User withdrawals

### Stocks
- `GET /api/v1/stocks` - List stocks
- `POST /api/v1/stocks/orders` - Buy/sell
- `GET /api/v1/stocks/portfolio/holdings` - Holdings

### Admin
- `GET /api/v1/admin/dashboard` - Statistics
- `PUT /api/v1/admin/deposits/{id}/confirm` - Confirm deposit
- `PUT /api/v1/admin/withdrawals/{id}/complete` - Complete withdrawal

## Investment Plans (Default)

| Plan | Min | Max | Daily | Duration | Total |
|------|-----|-----|-------|----------|-------|
| Starter | $100 | $999 | 0.5% | 30 days | 15% |
| Growth | $1,000 | $9,999 | 0.8% | 60 days | 48% |
| Premium | $10,000 | $49,999 | 1.2% | 90 days | 108% |
| VIP | $50,000 | $1M | 1.5% | 120 days | 180% |

## Security Notes

**Before going to production:**

1. Change all default passwords in `.env`
2. Generate secure random strings for:
   - `SECRET_KEY`
   - `JWT_SECRET_KEY`
3. Set `DEBUG=false`
4. Use HTTPS
5. Regularly backup database: `python manage.py backup`

## Database Backup

```bash
# Create backup
python manage.py backup

# List backups and restore
python manage.py restore

# Backups stored in: backups/
```

## Troubleshooting

**Database not found:**
```bash
python manage.py migrate
```

**Permission errors:**
```bash
chmod 755 data/
chmod 644 data/investment.db
```

**Check system:**
```bash
python manage.py check
```

## License

MIT License