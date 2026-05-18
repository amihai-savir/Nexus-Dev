# Active Directory SSO Setup Guide

## Overview

NexusOps supports automatic login using Windows/Active Directory credentials via SSO (Single Sign-On). When configured, users are automatically logged in using their Windows credentials without needing to enter username/password.

## How It Works

1. User accesses the application
2. Frontend attempts SSO login via `GET /api/v1/auth/sso`
3. Backend checks for Windows authentication headers (`X-Remote-User`, `Remote-User`)
4. If valid Windows username found, user is auto-logged in
5. If user doesn't exist and auto-creation is enabled, user is created from AD

## Configuration

### Environment Variables

Add these to your `.env` file or system environment:

```bash
# Active Directory domain (e.g., "CORP", "CONTOSO")
AD_DOMAIN=CORP

# LDAP server URL (optional, for full AD integration)
AD_SERVER=ldap://dc.corp.local

# Auto-create users from AD (default: true)
SSO_AUTO_CREATE_USERS=true
```

### Web Server Configuration

The web server must pass Windows credentials to the FastAPI application.

#### Option 1: IIS (Windows Server)

1. **Enable Windows Authentication** in IIS:
   ```powershell
   # Install Windows Authentication feature
   Install-WindowsFeature Web-Windows-Auth
   
   # Enable for your site
   Set-WebConfigurationProperty -Filter "/system.webServer/security/authentication/windowsAuthentication" -Name enabled -Value true -PSPath "IIS:\Sites\NexusOps"
   Set-WebConfigurationProperty -Filter "/system.webServer/security/authentication/anonymousAuthentication" -Name enabled -Value false -PSPath "IIS:\Sites\NexusOps"
   ```

2. **Configure IIS to pass credentials**:
   - IIS automatically sets `REMOTE_USER` header with Windows username
   - FastAPI will receive it as `request.scope['user']`

3. **Use IIS as reverse proxy** to FastAPI:
   ```xml
   <!-- web.config -->
   <system.webServer>
     <rewrite>
       <rules>
         <rule name="FastAPI">
           <match url="(.*)" />
           <action type="Rewrite" url="http://localhost:8001/{R:1}" />
         </rule>
       </rules>
     </rewrite>
   </system.webServer>
   ```

#### Option 2: Apache with mod_auth_sspi (Windows)

```apache
<Location />
    AuthType SSPI
    AuthName "NexusOps Login"
    SSPIAuth On
    SSPIAuthoritative On
    SSPIDomain CORP
    Require valid-user
    
    # Pass username to backend
    RequestHeader set X-Remote-User %{REMOTE_USER}e
</Location>

ProxyPass / http://localhost:8001/
ProxyPassReverse / http://localhost:8001/
```

#### Option 3: nginx with auth_request (Linux with Kerberos)

```nginx
location / {
    auth_request /auth;
    auth_request_set $user $upstream_http_x_remote_user;
    proxy_set_header X-Remote-User $user;
    proxy_pass http://localhost:8001;
}

location = /auth {
    internal;
    proxy_pass http://kerberos-auth-service;
}
```

## Testing SSO

### 1. Test SSO Endpoint Directly

```powershell
# Without SSO (should fail)
curl http://localhost:8001/api/v1/auth/sso

# With SSO header (simulating IIS)
curl -H "X-Remote-User: CORP\john.doe" http://localhost:8001/api/v1/auth/sso
```

### 2. Test in Browser

1. Configure IIS/Apache as described above
2. Access application through the web server (e.g., http://nexusops.corp.local)
3. You should be automatically logged in without seeing login page

### 3. Check Logs

Backend logs will show:
```
INFO: SSO authentication successful for user: john.doe
INFO: Auto-created user from AD: john.doe@corp
```

## Full LDAP Integration (Optional)

For complete Active Directory integration (user details, groups, etc.), install python-ldap:

```bash
pip install python-ldap
```

Then uncomment the LDAP code in `backend/app/services/sso_service.py`:

```python
# Query AD for user details
import ldap
conn = ldap.initialize(self.ad_server)
conn.simple_bind_s(f"{domain}\\{service_account}", password)
result = conn.search_s(
    f"DC={domain.replace('.', ',DC=')}",
    ldap.SCOPE_SUBTREE,
    f"(sAMAccountName={username})",
    ["mail", "displayName", "memberOf"]
)
user_data = result[0][1]
```

## Fallback to Manual Login

If SSO is not configured or fails, users can still login manually:
1. SSO attempt fails silently
2. User is redirected to `/login` page
3. User enters username/password
4. Standard JWT authentication is used

## Security Considerations

1. **HTTPS Required**: Always use HTTPS in production to protect credentials
2. **Token Security**: JWT tokens are stored in localStorage (consider httpOnly cookies for production)
3. **User Validation**: Validate users against AD groups for role-based access
4. **Audit Logging**: Log all SSO authentication attempts

## Troubleshooting

### SSO Not Working

1. **Check web server logs**: Ensure Windows auth is enabled
2. **Verify headers**: Check if `X-Remote-User` header is being passed
3. **Test endpoint**: Use curl with manual header to test
4. **Check environment**: Ensure `AD_DOMAIN` is set correctly

### Users Not Auto-Created

1. Check `SSO_AUTO_CREATE_USERS=true` in environment
2. Check backend logs for errors
3. Verify database permissions

### Wrong Username Format

SSO supports multiple formats:
- `DOMAIN\username` (Windows format)
- `username@domain.com` (UPN format)
- `username` (simple format, uses AD_DOMAIN)

All are normalized to lowercase username.

## Production Deployment

For production with SSO:

1. Deploy behind IIS with Windows Authentication
2. Set environment variables in IIS Application Settings
3. Use HTTPS with valid SSL certificate
4. Configure AD service account for LDAP queries
5. Set up monitoring for SSO failures
6. Enable audit logging

## Example: Complete IIS Setup

```powershell
# 1. Install IIS and features
Install-WindowsFeature Web-Server, Web-Windows-Auth, Web-WebSockets

# 2. Create application pool
New-WebAppPool -Name "NexusOps"
Set-ItemProperty IIS:\AppPools\NexusOps -Name managedRuntimeVersion -Value ""

# 3. Create site
New-Website -Name "NexusOps" -Port 443 -Ssl -PhysicalPath "C:\inetpub\NexusOps" -ApplicationPool "NexusOps"

# 4. Enable Windows Auth
Set-WebConfigurationProperty -Filter "/system.webServer/security/authentication/windowsAuthentication" -Name enabled -Value true -PSPath "IIS:\Sites\NexusOps"

# 5. Configure reverse proxy to FastAPI
# (Install URL Rewrite and ARR modules first)

# 6. Set environment variables
Set-WebConfigurationProperty -Filter "system.webServer/aspNetCore" -Name environmentVariables -Value @{AD_DOMAIN="CORP"; AD_SERVER="ldap://dc.corp.local"} -PSPath "IIS:\Sites\NexusOps"

# 7. Start FastAPI backend as Windows service
# (Use NSSM or similar to run as service)
```

## Support

For issues or questions about SSO setup, check:
- Backend logs: `backend/logs/`
- IIS logs: `C:\inetpub\logs\LogFiles\`
- Event Viewer: Windows Logs → Application
