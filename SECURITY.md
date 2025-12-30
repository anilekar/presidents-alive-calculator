# Security Documentation

## Overview

This document outlines the security measures implemented in the Presidents Alive Calculator application and provides guidelines for secure deployment.

## Security Features Implemented

### 1. Rate Limiting

Protection against DoS and brute-force attacks:

- **Global Limits**: 200 requests per day, 50 per hour per IP address
- **API Endpoint**: 30 requests per minute for `/api/presidents-alive`
- **Implementation**: Flask-Limiter with in-memory storage
- **Response**: Returns HTTP 429 when limits exceeded

### 2. Security Headers

Implemented via Flask-Talisman (production only):

- **Content Security Policy (CSP)**:
  - `default-src: 'self'` - Only load resources from same origin
  - `img-src: 'self' https://upload.wikimedia.org` - Allow Wikipedia images
  - `style-src: 'self' 'unsafe-inline'` - Required for inline styles
  - `script-src: 'self'` - No external scripts
  - `frame-ancestors: 'none'` - Prevent clickjacking
  - `base-uri: 'self'` - Prevent base tag injection
  - `form-action: 'self'` - Prevent form submission to external sites

- **HSTS (Strict-Transport-Security)**: Forces HTTPS for 1 year
- **X-Content-Type-Options**: Prevents MIME sniffing
- **X-Frame-Options**: DENY - Prevents clickjacking
- **X-XSS-Protection**: Enables browser XSS filtering
- **Referrer-Policy**: strict-origin-when-cross-origin

- **Feature Policy**: Disables geolocation, camera, microphone access

### 3. CORS Configuration

Environment-based CORS policy:

- **Development**: Allows localhost:5000 and 127.0.0.1:5000
- **Production**: Only allows origins specified in `ALLOWED_ORIGINS` environment variable
- **Credentials**: Disabled for security

### 4. Input Validation

Multiple layers of validation:

- **Type Validation**: Ensures start_year and end_year are integers
- **Length Validation**: Parameters limited to 10 characters max
- **Range Validation**: Years must be between 1700 and 2100
- **Logical Validation**: end_year >= start_year
- **DoS Prevention**: Maximum date range of 500 years
- **Request Size**: 1MB maximum request body size

### 5. Error Handling

Prevents information leakage:

- Custom error handlers for 400, 404, 405, 413, 429, 500
- Generic error messages to users
- Detailed errors logged server-side only
- No debug mode in production
- No stack traces exposed to users

### 6. Logging and Monitoring

Two-tier logging system:

- **Security Log** (`logs/security.log`):
  - Logs warnings and above
  - Directory traversal attempts
  - Rate limit violations
  - Invalid input attempts
  - Suspicious activity

- **Application Log** (`logs/app.log`):
  - General application events
  - API requests
  - Errors and exceptions

- **Log Rotation**: 10MB max size, 10 backup files
- **Format**: Timestamp, level, message, file location, line number

### 7. Path Traversal Protection

- Validates static file paths
- Blocks requests containing `..` or starting with `/`
- Logs suspicious attempts

### 8. Environment-Based Configuration

- **Development Mode**:
  - Debug enabled
  - Permissive CORS
  - No security headers (for easier development)

- **Production Mode**:
  - Debug disabled
  - Strict CORS
  - Full security headers
  - HTTPS enforcement
  - Localhost binding (use reverse proxy)

## Deployment Guidelines

### Prerequisites

1. Python 3.8 or higher
2. pip package manager
3. Reverse proxy (nginx or Apache) with SSL/TLS certificate
4. Domain name with DNS configured

### Step 1: Environment Setup

1. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` with your production values:
   ```
   FLASK_ENV=production
   ALLOWED_ORIGINS=https://yourdomain.com
   SECRET_KEY=<generate-random-key>
   ```

3. Generate a secure secret key:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

### Step 2: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 3: Configure Reverse Proxy

#### Example nginx configuration:

```nginx
server {
    listen 443 ssl http2;
    server_name yourdomain.com;

    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}

# Redirect HTTP to HTTPS
server {
    listen 80;
    server_name yourdomain.com;
    return 301 https://$server_name$request_uri;
}
```

#### Example Apache configuration:

```apache
<VirtualHost *:443>
    ServerName yourdomain.com

    SSLEngine on
    SSLCertificateFile /path/to/cert.pem
    SSLCertificateKeyFile /path/to/key.pem
    SSLProtocol all -SSLv3 -TLSv1 -TLSv1.1
    SSLCipherSuite HIGH:!aNULL:!MD5

    ProxyPass / http://127.0.0.1:5000/
    ProxyPassReverse / http://127.0.0.1:5000/

    RequestHeader set X-Forwarded-Proto "https"
    RequestHeader set X-Forwarded-For %{REMOTE_ADDR}s
</VirtualHost>

<VirtualHost *:80>
    ServerName yourdomain.com
    Redirect permanent / https://yourdomain.com/
</VirtualHost>
```

### Step 4: Run the Application

For production, use a production WSGI server like Gunicorn or uWSGI:

#### Using Gunicorn:

1. Install Gunicorn:
   ```bash
   pip install gunicorn
   ```

2. Run the application:
   ```bash
   gunicorn -w 4 -b 127.0.0.1:5000 app:app
   ```

3. For systemd service, create `/etc/systemd/system/presidents-app.service`:
   ```ini
   [Unit]
   Description=Presidents Alive Calculator
   After=network.target

   [Service]
   User=www-data
   WorkingDirectory=/path/to/USPresidents
   Environment="FLASK_ENV=production"
   ExecStart=/usr/bin/gunicorn -w 4 -b 127.0.0.1:5000 app:app
   Restart=always

   [Install]
   WantedBy=multi-user.target
   ```

4. Enable and start:
   ```bash
   sudo systemctl enable presidents-app
   sudo systemctl start presidents-app
   ```

### Step 5: SSL/TLS Certificate

Use Let's Encrypt for free SSL certificates:

```bash
# Install certbot
sudo apt-get install certbot python3-certbot-nginx

# Get certificate
sudo certbot --nginx -d yourdomain.com

# Auto-renewal is configured by default
```

### Step 6: Firewall Configuration

```bash
# Allow only necessary ports
sudo ufw allow 22/tcp   # SSH
sudo ufw allow 80/tcp   # HTTP (for redirect)
sudo ufw allow 443/tcp  # HTTPS
sudo ufw enable
```

## Security Checklist

Before deploying to production, verify:

- [ ] `FLASK_ENV=production` in `.env`
- [ ] `ALLOWED_ORIGINS` configured with your domain
- [ ] Strong `SECRET_KEY` generated and configured
- [ ] `.env` file not committed to version control
- [ ] SSL/TLS certificate installed and valid
- [ ] Reverse proxy configured and tested
- [ ] HTTPS redirection working
- [ ] Rate limiting tested and working
- [ ] Security headers verified (use securityheaders.com)
- [ ] Logs directory has proper write permissions
- [ ] Application running as non-root user
- [ ] Firewall configured to block unnecessary ports
- [ ] Regular backups configured
- [ ] Monitoring/alerting configured for errors and attacks

## Monitoring and Maintenance

### Log Monitoring

Regularly check logs for:
- Rate limit violations (potential attacks)
- Directory traversal attempts
- Unusual error rates
- Excessive failed requests from single IPs

```bash
# Check security log
tail -f logs/security.log

# Check application log
tail -f logs/app.log

# Find rate limit violations
grep "Rate limit exceeded" logs/security.log
```

### Updates

Keep dependencies updated:

```bash
# Check for outdated packages
pip list --outdated

# Update specific package
pip install --upgrade flask

# Update all packages (test first!)
pip install --upgrade -r requirements.txt
```

### Backup Strategy

1. **Data**: Backup `data/presidents.json`
2. **Logs**: Archive `logs/` directory monthly
3. **Configuration**: Backup `.env` securely (encrypted)

## Incident Response

If you detect suspicious activity:

1. **Immediate**: Review logs to understand the attack
2. **Block**: Add IP to firewall if necessary
3. **Update**: Patch any discovered vulnerabilities
4. **Monitor**: Watch for continued attempts
5. **Document**: Record incident details and response

## Known Limitations

1. **Rate Limiting**: Uses in-memory storage, resets on restart
   - For production, consider Redis: `storage_uri="redis://localhost:6379"`

2. **Logging**: File-based logging
   - For high-traffic sites, consider centralized logging (ELK stack, CloudWatch)

3. **Horizontal Scaling**: Current setup is single-instance
   - For multiple instances, use shared rate limit storage and session management

## Security Contact

For security concerns or to report vulnerabilities, please contact: [your-security-email@domain.com]

## Compliance

This application implements security best practices aligned with:
- OWASP Top 10 mitigation strategies
- CWE/SANS Top 25 Most Dangerous Software Weaknesses
- NIST Cybersecurity Framework

## Additional Resources

- [OWASP Secure Coding Practices](https://owasp.org/www-project-secure-coding-practices-quick-reference-guide/)
- [Flask Security Best Practices](https://flask.palletsprojects.com/en/latest/security/)
- [Mozilla Web Security Guidelines](https://infosec.mozilla.org/guidelines/web_security)
