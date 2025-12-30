# Deployment Guide - Presidents Alive Calculator

## Quick Start

### Development Environment

1. **Clone and Setup**
   ```bash
   cd USPresidents
   pip install -r requirements.txt
   ```

2. **Run Development Server**
   ```bash
   python app.py
   ```

3. **Access Application**
   Open browser to: http://127.0.0.1:5000

### Production Deployment

## Option 1: Traditional Server Deployment

### Prerequisites
- Ubuntu 20.04+ or similar Linux distribution
- Python 3.8+
- nginx
- Domain name with DNS configured
- Root or sudo access

### Step-by-Step Deployment

#### 1. Server Setup

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Python and dependencies
sudo apt install python3 python3-pip python3-venv nginx certbot python3-certbot-nginx -y

# Create application user
sudo useradd -m -s /bin/bash presidents-app
sudo su - presidents-app
```

#### 2. Application Setup

```bash
# Clone or upload your application
cd ~
# (upload your application files here)

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
pip install gunicorn

# Create .env file
cp .env.example .env
nano .env
```

Edit `.env`:
```
FLASK_ENV=production
ALLOWED_ORIGINS=https://yourdomain.com
SECRET_KEY=<your-generated-secret-key>
```

Generate secret key:
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

#### 3. Create Systemd Service

Exit to root/sudo user, then:

```bash
sudo nano /etc/systemd/system/presidents-app.service
```

Add this content:
```ini
[Unit]
Description=Presidents Alive Calculator
After=network.target

[Service]
User=presidents-app
Group=presidents-app
WorkingDirectory=/home/presidents-app/USPresidents
Environment="PATH=/home/presidents-app/USPresidents/venv/bin"
ExecStart=/home/presidents-app/USPresidents/venv/bin/gunicorn --workers 4 --bind 127.0.0.1:5000 app:app

Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl daemon-reload
sudo systemctl enable presidents-app
sudo systemctl start presidents-app
sudo systemctl status presidents-app
```

#### 4. Configure nginx

```bash
sudo nano /etc/nginx/sites-available/presidents-app
```

Add this configuration:
```nginx
server {
    listen 80;
    server_name yourdomain.com www.yourdomain.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /static {
        alias /home/presidents-app/USPresidents/static;
        expires 30d;
        add_header Cache-Control "public, immutable";
    }
}
```

Enable site:
```bash
sudo ln -s /etc/nginx/sites-available/presidents-app /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

#### 5. Setup SSL with Let's Encrypt

```bash
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com
```

Follow prompts to configure automatic HTTPS redirection.

#### 6. Configure Firewall

```bash
sudo ufw allow 'Nginx Full'
sudo ufw allow OpenSSH
sudo ufw enable
```

#### 7. Verify Deployment

Test the application:
```bash
curl https://yourdomain.com
curl "https://yourdomain.com/api/presidents-alive?start_year=1980&end_year=1985"
```

Check security headers:
```bash
curl -I https://yourdomain.com
```

## Option 2: Docker Deployment

### Create Dockerfile

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

COPY . .

RUN mkdir -p logs && chmod 777 logs

EXPOSE 5000

CMD ["gunicorn", "--workers", "4", "--bind", "0.0.0.0:5000", "app:app"]
```

### Create docker-compose.yml

```yaml
version: '3.8'

services:
  web:
    build: .
    ports:
      - "5000:5000"
    environment:
      - FLASK_ENV=production
      - ALLOWED_ORIGINS=https://yourdomain.com
      - SECRET_KEY=${SECRET_KEY}
    volumes:
      - ./logs:/app/logs
      - ./data:/app/data
    restart: unless-stopped
```

### Deploy with Docker

```bash
# Build and run
docker-compose up -d

# View logs
docker-compose logs -f

# Stop
docker-compose down
```

## Option 3: Platform as a Service (PaaS)

### Heroku Deployment

1. **Create Procfile**
   ```
   web: gunicorn app:app
   ```

2. **Create runtime.txt**
   ```
   python-3.11.0
   ```

3. **Deploy**
   ```bash
   heroku create your-app-name
   heroku config:set FLASK_ENV=production
   heroku config:set SECRET_KEY=your-secret-key
   heroku config:set ALLOWED_ORIGINS=https://your-app-name.herokuapp.com
   git push heroku main
   ```

### AWS Elastic Beanstalk

1. **Install EB CLI**
   ```bash
   pip install awsebcli
   ```

2. **Initialize**
   ```bash
   eb init -p python-3.11 presidents-app
   ```

3. **Create environment**
   ```bash
   eb create presidents-production
   ```

4. **Set environment variables**
   ```bash
   eb setenv FLASK_ENV=production SECRET_KEY=your-secret-key ALLOWED_ORIGINS=your-domain
   ```

5. **Deploy**
   ```bash
   eb deploy
   ```

### DigitalOcean App Platform

1. Connect GitHub repository
2. Configure environment variables in dashboard
3. Deploy automatically on git push

## Post-Deployment Tasks

### 1. Monitor Logs

```bash
# Systemd service logs
sudo journalctl -u presidents-app -f

# Application logs
tail -f /home/presidents-app/USPresidents/logs/app.log
tail -f /home/presidents-app/USPresidents/logs/security.log
```

### 2. Setup Log Rotation

```bash
sudo nano /etc/logrotate.d/presidents-app
```

Add:
```
/home/presidents-app/USPresidents/logs/*.log {
    daily
    rotate 30
    compress
    delaycompress
    notifempty
    missingok
    copytruncate
}
```

### 3. Setup Monitoring

Consider using:
- **Uptime monitoring**: UptimeRobot, Pingdom
- **Error tracking**: Sentry
- **Performance**: New Relic, DataDog
- **Log aggregation**: Papertrail, Loggly

### 4. Backup Strategy

```bash
# Create backup script
cat > /home/presidents-app/backup.sh << 'EOF'
#!/bin/bash
BACKUP_DIR="/home/presidents-app/backups"
DATE=$(date +%Y%m%d_%H%M%S)

mkdir -p $BACKUP_DIR
cd /home/presidents-app/USPresidents

# Backup data
tar -czf $BACKUP_DIR/data_$DATE.tar.gz data/

# Backup logs
tar -czf $BACKUP_DIR/logs_$DATE.tar.gz logs/

# Keep only last 30 days
find $BACKUP_DIR -name "*.tar.gz" -mtime +30 -delete
EOF

chmod +x /home/presidents-app/backup.sh

# Add to crontab
crontab -e
# Add: 0 2 * * * /home/presidents-app/backup.sh
```

### 5. Performance Tuning

**Gunicorn Workers**: Calculate as `(2 x CPU cores) + 1`
```bash
# For 2 CPU cores
--workers 5
```

**nginx Caching**: Add to nginx config
```nginx
proxy_cache_path /var/cache/nginx levels=1:2 keys_zone=api_cache:10m inactive=60m;

location /api/ {
    proxy_cache api_cache;
    proxy_cache_valid 200 5m;
    proxy_cache_key "$scheme$request_method$host$request_uri";
}
```

## Troubleshooting

### Application Won't Start

```bash
# Check service status
sudo systemctl status presidents-app

# Check logs
sudo journalctl -u presidents-app -n 50

# Check Python errors
source venv/bin/activate
python app.py
```

### Rate Limiting Issues

For production with multiple instances, upgrade to Redis-based rate limiting:

```bash
# Install Redis
sudo apt install redis-server

# Update requirements.txt
echo "redis==5.0.0" >> requirements.txt
pip install redis
```

Update [app.py:69](app.py#L69):
```python
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["200 per day", "50 per hour"],
    storage_uri="redis://localhost:6379",  # Changed from memory://
    strategy="fixed-window"
)
```

### CORS Issues

Check `ALLOWED_ORIGINS` in `.env`:
```bash
# View current value
cat .env | grep ALLOWED_ORIGINS

# Update if needed
nano .env
sudo systemctl restart presidents-app
```

### SSL Certificate Renewal

Certbot auto-renews, but to test:
```bash
sudo certbot renew --dry-run
```

### High Memory Usage

Reduce Gunicorn workers:
```bash
sudo nano /etc/systemd/system/presidents-app.service
# Change --workers 4 to --workers 2
sudo systemctl daemon-reload
sudo systemctl restart presidents-app
```

## Scaling Considerations

### Horizontal Scaling

For high traffic:

1. **Load Balancer**: nginx, HAProxy, or cloud load balancer
2. **Redis**: Shared rate limiting and session storage
3. **Multiple App Instances**: Run on different ports/servers
4. **Static CDN**: Serve static files from CloudFront, Cloudflare

### Database Migration

Currently uses JSON file. For high concurrency:

1. **Migrate to PostgreSQL/MySQL**
2. **Cache frequently accessed data** (Redis)
3. **Implement database connection pooling**

## Security Maintenance

### Regular Updates

```bash
# Monthly security updates
sudo apt update && sudo apt upgrade -y

# Python package updates (test first!)
source venv/bin/activate
pip list --outdated
pip install --upgrade package-name

# SSL certificate check
sudo certbot certificates
```

### Security Scanning

```bash
# Check for vulnerable dependencies
pip install safety
safety check

# Web application scanning
nikto -h https://yourdomain.com
```

### Audit Logs

```bash
# Check for attacks
grep "Rate limit exceeded" logs/security.log
grep "Directory traversal" logs/security.log
grep "Invalid input" logs/security.log

# Analyze access patterns
awk '{print $1}' /var/log/nginx/access.log | sort | uniq -c | sort -rn | head -10
```

## Rollback Procedure

If deployment fails:

```bash
# Stop service
sudo systemctl stop presidents-app

# Restore from backup
cd /home/presidents-app
mv USPresidents USPresidents.broken
tar -xzf backups/data_YYYYMMDD_HHMMSS.tar.gz

# Restart service
sudo systemctl start presidents-app
```

## Support and Maintenance

For ongoing support:
- Monitor logs daily
- Review security alerts weekly
- Update dependencies monthly
- Backup data daily
- Test disaster recovery quarterly

## Additional Resources

- [SECURITY.md](SECURITY.md) - Detailed security documentation
- [Flask Deployment Documentation](https://flask.palletsprojects.com/en/latest/deploying/)
- [Gunicorn Documentation](https://docs.gunicorn.org/)
- [nginx Documentation](https://nginx.org/en/docs/)
