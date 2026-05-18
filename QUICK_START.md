# Quick Start Guide

## Testing SSO Right Now (Without IIS)

The backend is now running with **SSO_TEST_MODE=true**, which means you can test SSO immediately!

### Steps:

1. **Go to login page**: http://localhost:3000/login

2. **Click "Sign in with Windows / Active Directory"** button

3. **What happens**:
   - Backend detects you're in test mode
   - Uses your current Windows username (e.g., `savira`)
   - Auto-creates your user account
   - Logs you in automatically

4. **You're in!** You'll be redirected to the dashboard

### If SSO Button Shows Error:

The error message will tell you exactly what's wrong:
- "Windows authentication not available" = SSO_TEST_MODE not enabled
- "User not found" = Auto-create is disabled
- Check backend console for `[SSO TEST MODE]` message

## Using Documents Feature

Once logged in:

1. **Click "Documents"** in sidebar
2. **Click "+" button** or "Create Your First Space"
3. **Create a Space** (e.g., "My Workspace")
4. **Hover over space** → Click **+** → Create Section (e.g., "Notes")
5. **Hover over section** → Click **+** → Create Page (e.g., "Test Page")
6. **Start editing** with the rich text editor!

## Regular Login (Without SSO)

If you want to test regular login:

1. Go to http://localhost:3000/register
2. Create an account
3. Login with username/password

## Production SSO (With IIS/Apache)

For production deployment with real Active Directory SSO:

1. **Read**: `SSO_SETUP.md` for complete configuration
2. **Deploy behind IIS** with Windows Authentication enabled
3. **Set environment variables**:
   ```
   AD_DOMAIN=CORP
   AD_SERVER=ldap://dc.corp.local
   SSO_AUTO_CREATE_USERS=true
   SSO_TEST_MODE=false  # Disable test mode in production!
   ```

## Current Backend Status

Backend is running with:
- **Port**: 8001
- **SSO Test Mode**: ENABLED
- **Auto-Create Users**: ENABLED
- **Database**: SQLite (nexusops.db)

Your Windows username will be used for SSO login.

## Troubleshooting

### SSO button does nothing
- Check browser console (F12) for errors
- Check backend console for `[SSO TEST MODE]` message
- Ensure backend is running with `SSO_TEST_MODE=true`

### "SSO not configured" error
- Backend not running with test mode
- Restart backend with: `$env:SSO_TEST_MODE="true"; python -m uvicorn app.main:app --port 8001`

### Can't create space
- Make sure you're logged in
- Check backend logs for errors
- Try refreshing the page

## Next Steps

1. **Test SSO**: Click the SSO button on login page
2. **Create content**: Make spaces, sections, pages
3. **Try rich editor**: Use all the formatting features
4. **Upload files**: Attach documents to pages
5. **Set permissions**: Control who can view/edit pages

## Environment Variables (Backend)

Current settings:
```bash
SSO_TEST_MODE=true          # Uses current Windows user
SSO_AUTO_CREATE_USERS=true  # Auto-creates users from AD
AD_DOMAIN=                  # Optional: Your AD domain
AD_SERVER=                  # Optional: LDAP server URL
```

To change, restart backend with different env vars:
```powershell
$env:SSO_TEST_MODE="true"
$env:SSO_AUTO_CREATE_USERS="true"
python -m uvicorn app.main:app --port 8001
```

## Documentation

- **SSO Setup**: `SSO_SETUP.md` - Complete Active Directory configuration
- **Documents Guide**: `DOCUMENTS_GUIDE.md` - How to use the documents feature
- **Main README**: `README.md` - Full project documentation
- **API Docs**: http://localhost:8001/docs - Interactive API documentation

## Support

If you encounter issues:
1. Check backend console for error messages
2. Check browser console (F12) for frontend errors
3. Review the relevant documentation file
4. Check the git commit history for recent changes
