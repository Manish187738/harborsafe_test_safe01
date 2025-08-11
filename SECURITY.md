# Security Policy

##  Reporting Vulnerabilities  

- Description of the issue.  
- Steps to reproduce.  
- Impact assessment.  
**Response Time**: We will acknowledge within 24 hours and resolve critical issues within 72 hours.  
**Disclosure**: Do **not** publicly share vulnerabilities without explicit approval.  

##  Branch Protections  
### Protected Branches  
- `main` → Production-ready code (requires **2 approvals**).  
- `prod` → Mirrors live environment (requires **2 approvals**).  
- `dev` → Active development (requires **1 approval**).  
- `staging` → Pre-release testing (requires **1 approval**).  

### Rule  
- **Signed commits**: Required for `main` and `prod`.  


##  Bug Fixes & Hotfixes  
1. **Critical bugs**:  
   - Branch from `prod` → `bug/fix-<description>`.  
   - Fix → PR into `prod` → Merge into `dev`/`main`.  
2. **Non-critical bugs**:  
   - Branch from `dev` → `bug/fix-<description>`.  
   - Fix → PR into `dev`.  

