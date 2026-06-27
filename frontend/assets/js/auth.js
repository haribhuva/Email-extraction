// ==========================================================================
// MailLens Authentication Logic
// ==========================================================================

const auth = {
    init() {
        this.loginForm = document.getElementById('login-form');
        this.setupForm = document.getElementById('setup-form');
        this.logoutBtn = document.getElementById('logout-btn');
        
        if(this.loginForm) {
            this.loginForm.addEventListener('submit', this.handleLogin.bind(this));
        }
        if(this.setupForm) {
            this.setupForm.addEventListener('submit', this.handleSetup.bind(this));
        }
        if(this.logoutBtn) {
            this.logoutBtn.addEventListener('click', this.handleLogout.bind(this));
        }
        
        // Force login every time the page loads
        localStorage.removeItem('maillens_token');
        localStorage.removeItem('maillens_user');
        
        this.checkAuth();
    },

    checkAuth() {
        const token = localStorage.getItem('maillens_token');
        if (token) {
            app.switchView('dashboard-view');
            // Mock setting user info
            const user = JSON.parse(localStorage.getItem('maillens_user') || '{}');
            ui.updateUserInfo(user);
            app.loadSection('overview-section');
        } else {
            app.switchView('login-view');
        }
    },

    async handleLogin(e) {
        e.preventDefault();
        const emailInput = document.getElementById('loginEmail');
        const passInput = document.getElementById('loginPassword');
        const submitBtn = e.target.querySelector('button[type="submit"]');
        
        const originalText = submitBtn.innerHTML;
        submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span> Signing in...';
        submitBtn.disabled = true;

        try {
            const res = await api.login(emailInput.value, passInput.value);
            
            if (res.needs_setup) {
                // Switch to setup view and pass email
                document.getElementById('setupEmail').value = emailInput.value;
                app.switchView('setup-view');
            } else {
                localStorage.setItem('maillens_token', res.token);
                localStorage.setItem('maillens_user', JSON.stringify(res.user));
                
                ui.updateUserInfo(res.user);
                app.switchView('dashboard-view');
                app.loadSection('overview-section');
            }
        } catch (error) {
            alert('Login failed: ' + error.message);
        } finally {
            submitBtn.innerHTML = originalText;
            submitBtn.disabled = false;
        }
    },

    async handleSetup(e) {
        e.preventDefault();
        const email = document.getElementById('setupEmail').value;
        const pass = document.getElementById('setupPassword').value;
        const confirmPass = document.getElementById('setupConfirmPassword').value;
        const submitBtn = e.target.querySelector('button[type="submit"]');

        if (pass !== confirmPass) {
            alert('Passwords do not match');
            return;
        }
        
        const originalText = submitBtn.innerHTML;
        submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span> Setting password...';
        submitBtn.disabled = true;

        try {
            const res = await api.setup(email, pass, confirmPass);
            localStorage.setItem('maillens_token', res.token);
            localStorage.setItem('maillens_user', JSON.stringify(res.user));
            
            ui.updateUserInfo(res.user);
            app.switchView('dashboard-view');
            app.loadSection('overview-section');
        } catch (error) {
            alert('Setup failed: ' + error.message);
        } finally {
            submitBtn.innerHTML = originalText;
            submitBtn.disabled = false;
        }
    },

    handleLogout(e) {
        if(e) e.preventDefault();
        localStorage.removeItem('maillens_token');
        localStorage.removeItem('maillens_user');
        app.switchView('login-view');
    }
};
