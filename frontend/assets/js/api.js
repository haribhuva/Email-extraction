// ==========================================================================
// MailLens API Wrapper
// ==========================================================================

const api = {
    // Base URL for the backend API
    baseURL: 'http://localhost:8000/api',

    // Helper to get auth headers
    getHeaders() {
        const token = localStorage.getItem('maillens_token');
        return {
            'Content-Type': 'application/json',
            'Authorization': token ? `Bearer ${token}` : ''
        };
    },

    async _fetchJSON(endpoint, options = {}) {
        const res = await fetch(`${this.baseURL}${endpoint}`, options);
        const data = await res.json();
        if (!res.ok) {
            throw new Error(data.detail || data.message || 'API Request failed');
        }
        return data;
    },

    async login(email, password) {
        return this._fetchJSON('/auth/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password })
        });
    },

    async setup(email, password, confirm_password) {
        return this._fetchJSON('/auth/setup', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password, confirm_password })
        });
    },

    async updatePassword(currentPassword, newPassword) {
        return this._fetchJSON('/auth/update-password', {
            method: 'POST',
            headers: this.getHeaders(),
            body: JSON.stringify({
                current_password: currentPassword,
                new_password: newPassword
            })
        });
    },

    async getUniqueEmails(date = null) {
        let url = '/emails';
        if (date) {
            url += `?date=${encodeURIComponent(date)}`;
        }
        return this._fetchJSON(url, {
            headers: this.getHeaders()
        });
    },

    async globalSearch(query) {
        return this._fetchJSON(`/search?q=${encodeURIComponent(query)}`, {
            headers: this.getHeaders()
        });
    },

    async getOverview() {
        return this._fetchJSON('/overview', {
            headers: this.getHeaders()
        });
    },

    async searchById(id) {
        return this._fetchJSON(`/emails/search?id=${encodeURIComponent(id)}`, {
            headers: this.getHeaders()
        });
    },

    async getSubjectsByEmail(email) {
        return this._fetchJSON(`/emails/${encodeURIComponent(email)}/subjects`, {
            headers: this.getHeaders()
        });
    },

    async getThreadMessages(email, subject) {
        return this._fetchJSON(`/emails/${encodeURIComponent(email)}/thread?subject=${encodeURIComponent(subject)}`, {
            headers: this.getHeaders()
        });
    },

    async getDirectoryContacts(viewMode = 'mail') {
        return this._fetchJSON(`/directory?view_by=${encodeURIComponent(viewMode)}`, {
            headers: this.getHeaders()
        });
    },

    async getContactBook() {
        return this._fetchJSON('/contact-book', {
            headers: this.getHeaders()
        });
    }
};
