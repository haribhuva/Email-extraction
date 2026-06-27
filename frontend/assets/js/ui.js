// ==========================================================================
// MailLens UI Logic (Tables, Modals, Theming)
// ==========================================================================

const ui = {
    emailsData: [], // Cache for filtering

    init() {
        // Filters
        this.filterEmailInput = document.getElementById('filterEmail');
        
        if(this.filterEmailInput) {
            this.filterEmailInput.addEventListener('keyup', this.debounce(() => this.filterTable(), 300));
        }
        
        const globalSearchInput = document.getElementById('globalSearchInput');
        if (globalSearchInput) {
            globalSearchInput.addEventListener('keypress', async (e) => {
                if (e.key === 'Enter') {
                    const query = e.target.value.trim();
                    if (!query) return;

                    app.loadSection('search-results-section');
                    document.getElementById('search-results-query').textContent = `Showing results for: "${query}"`;
                    
                    const tableBody = document.querySelector('#search-results-table tbody');
                    const loading = document.getElementById('search-results-loading');
                    const empty = document.getElementById('search-results-empty');
                    
                    tableBody.innerHTML = '';
                    loading.classList.remove('d-none');
                    empty.classList.add('d-none');
                    
                    try {
                        const results = await api.globalSearch(query);
                        loading.classList.add('d-none');
                        
                        if (!results || results.length === 0) {
                            empty.classList.remove('d-none');
                        } else {
                            results.forEach(msg => {
                                const tr = document.createElement('tr');
                                tr.className = 'cursor-pointer';
                                tr.onclick = () => ui.showEmailDetails(msg);
                                
                                const senderName = msg.name || msg.from_header || 'Unknown';
                                const avatarLetter = senderName.charAt(0).toUpperCase();
                                
                                tr.innerHTML = `
                                    <td class="ps-4 py-3 rounded-start-3">
                                        <div class="d-flex align-items-center">
                                            <div class="avatar-circle bg-primary-subtle text-primary me-3 fw-bold">${avatarLetter}</div>
                                            <div>
                                                <div class="fw-bold text-dark">${senderName}</div>
                                                <small class="text-muted">${msg.from_header}</small>
                                            </div>
                                        </div>
                                    </td>
                                    <td class="py-3">
                                        <div class="fw-medium text-dark text-truncate" style="max-width: 300px;">${msg.subject || 'No Subject'}</div>
                                    </td>
                                    <td class="py-3">
                                        <div class="text-muted">${msg.date} <span class="ms-1 opacity-75">${msg.time}</span></div>
                                    </td>
                                    <td class="py-3 rounded-end-3 text-end pe-4">
                                        <button class="btn btn-sm btn-light rounded-pill px-3 shadow-sm">View <i class="bi bi-chevron-right ms-1"></i></button>
                                    </td>
                                `;
                                tableBody.appendChild(tr);
                            });
                        }
                    } catch (error) {
                        loading.classList.add('d-none');
                        ui.showToast('Failed to fetch search results.', 'danger');
                    }
                }
            });
        }
        const offcanvasSearchInput = document.getElementById('offcanvasSearchInput');
        if (offcanvasSearchInput) {
            offcanvasSearchInput.addEventListener('keyup', this.debounce((e) => {
                const query = e.target.value.toLowerCase();
                if (this.currentEmailSubjects) {
                    const filtered = this.currentEmailSubjects.filter(sub => 
                        sub.subject.toLowerCase().includes(query)
                    );
                    this.renderOffcanvasSubjects(filtered, this.currentEmail);
                }
            }, 300));
        }
        
        this.setupSettings();
    },

    showToast(message, type = 'success') {
        const toastContainer = document.getElementById('toast-container') || (() => {
            const tc = document.createElement('div');
            tc.id = 'toast-container';
            tc.className = 'position-fixed bottom-0 end-0 p-3';
            tc.style.zIndex = '1055';
            document.body.appendChild(tc);
            return tc;
        })();
        
        const toastEl = document.createElement('div');
        toastEl.className = `toast align-items-center text-bg-${type} border-0 show mb-2 shadow`;
        toastEl.setAttribute('role', 'alert');
        toastEl.innerHTML = `
          <div class="d-flex">
            <div class="toast-body fw-medium">${message}</div>
            <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
          </div>
        `;
        toastContainer.appendChild(toastEl);
        
        // Handle dismiss button
        toastEl.querySelector('.btn-close').addEventListener('click', () => {
            toastEl.classList.remove('show');
            setTimeout(() => toastEl.remove(), 300);
        });
        
        setTimeout(() => {
            if (toastEl.parentElement) {
                toastEl.classList.remove('show');
                setTimeout(() => toastEl.remove(), 300);
            }
        }, 3000);
    },

    setupSettings() {
        // Password Form
        const passwordForm = document.getElementById('password-form');
        if (passwordForm) {
            passwordForm.addEventListener('submit', async (e) => {
                e.preventDefault();
                const btn = passwordForm.querySelector('button');
                const inputs = passwordForm.querySelectorAll('input[type="password"]');
                const currentPassword = inputs[0].value;
                const newPassword = inputs[1].value;
                
                if(!currentPassword || !newPassword) {
                    this.showToast('Please fill all fields', 'warning');
                    return;
                }
                
                const origText = btn.innerHTML;
                btn.innerHTML = '<span class="spinner-border spinner-border-sm"></span> Updating...';
                btn.disabled = true;
                
                try {
                    await api.updatePassword(currentPassword, newPassword);
                    this.showToast('Password updated successfully in DB!', 'success');
                    passwordForm.reset();
                } catch (error) {
                    this.showToast(error.message || 'Failed to update password', 'danger');
                } finally {
                    btn.innerHTML = origText;
                    btn.disabled = false;
                }
            });
        }
        
        // Dark Mode Toggle (Settings Page & Header Icon)
        const darkModeSwitch = document.getElementById('darkModeSwitch');
        const headerDarkModeToggle = document.getElementById('header-darkmode-toggle');
        
        const toggleDarkMode = (isDark) => {
            if (isDark) {
                document.body.setAttribute('data-bs-theme', 'dark');
                if (darkModeSwitch) darkModeSwitch.checked = true;
                if (headerDarkModeToggle) headerDarkModeToggle.innerHTML = '<i class="bi bi-sun"></i>';
                this.showToast('Dark Mode Enabled', 'dark');
            } else {
                document.body.removeAttribute('data-bs-theme');
                if (darkModeSwitch) darkModeSwitch.checked = false;
                if (headerDarkModeToggle) headerDarkModeToggle.innerHTML = '<i class="bi bi-moon-stars"></i>';
                this.showToast('Dark Mode Disabled', 'secondary');
            }
        };

        if (darkModeSwitch) {
            darkModeSwitch.addEventListener('change', (e) => {
                toggleDarkMode(e.target.checked);
            });
        }
        
        if (headerDarkModeToggle) {
            headerDarkModeToggle.addEventListener('click', () => {
                const isDark = document.body.getAttribute('data-bs-theme') === 'dark';
                toggleDarkMode(!isDark);
            });
        }
        
        // Notifications Toggle
        const notifSwitch = document.getElementById('notifSwitch');
        if (notifSwitch) {
            notifSwitch.addEventListener('change', (e) => {
                if (e.target.checked) {
                    this.showToast('Email Notifications Enabled', 'primary');
                } else {
                    this.showToast('Email Notifications Disabled', 'secondary');
                }
            });
        }
    },

    updateUserInfo(user) {
        const nameEl = document.getElementById('sidebar-user-name');
        const greetingEl = document.getElementById('greeting-text');
        
        if(nameEl && user.name) nameEl.textContent = user.name;
        if(greetingEl && user.name) greetingEl.textContent = `Hello, ${user.name}`;
    },

    getRecentActivityKey() {
        const userStr = localStorage.getItem('maillens_user');
        if(userStr) {
            try {
                const user = JSON.parse(userStr);
                if(user.email) return `maillens_recent_activity_${user.email}`;
            } catch(e) {}
        }
        return 'maillens_recent_activity';
    },

    async loadOverview() {
        try {
            const data = await api.getOverview();
            
            const threadsEl = document.getElementById('stat-threads');
            const emailsEl = document.getElementById('stat-emails');
            
            if(threadsEl) threadsEl.textContent = data.total_threads.toLocaleString();
            if(emailsEl) emailsEl.textContent = data.total_emails.toLocaleString();
            
            const listEl = document.getElementById('recent-activity-list');
            if(listEl) {
                listEl.innerHTML = '';
                const key = this.getRecentActivityKey();
                const recentActivities = JSON.parse(localStorage.getItem(key) || '[]');
                
                if(recentActivities && recentActivities.length > 0) {
                    recentActivities.forEach(item => {
                        let clickAction = '';
                        let cursorClass = '';
                        if (item.type === 'thread') {
                            const encodedSub = (item.subject || '').replace(/'/g, "\\'").replace(/"/g, '&quot;');
                            const encodedEmail = (item.email || '').replace(/'/g, "\\'").replace(/"/g, '&quot;');
                            clickAction = `onclick="ui.openThread('${encodedEmail}', '${encodedSub}')"`;
                            cursorClass = 'cursor-pointer';
                        } else if (item.type === 'contact') {
                            const encodedEmail = (item.email || '').replace(/'/g, "\\'").replace(/"/g, '&quot;');
                            const encodedName = (item.name || '').replace(/'/g, "\\'").replace(/"/g, '&quot;');
                            clickAction = `onclick="app.loadSection('emails-section'); ui.openEmailDetails({email: '${encodedEmail}', name: '${encodedName}'})"`;
                            cursorClass = 'cursor-pointer';
                        }

                        listEl.innerHTML += `
                            <div class="d-flex align-items-start border-bottom pb-2 pt-2 transition-all rounded px-1 hover-bg-light ${cursorClass}" ${clickAction}>
                                <div class="bg-light p-2 rounded-3 me-3 text-primary">
                                    <i class="bi bi-eye"></i>
                                </div>
                                <div class="w-100">
                                    <h6 class="mb-0 fw-semibold fs-6 text-truncate" style="max-width: 200px;" title="${item.title}">${item.title}</h6>
                                    <div class="d-flex justify-content-between">
                                        <small class="text-muted text-truncate" style="max-width: 150px;">${item.subtitle}</small>
                                        <small class="text-muted" style="font-size: 0.75rem;">${item.date}</small>
                                    </div>
                                </div>
                            </div>
                        `;
                    });
                } else {
                    listEl.innerHTML = '<div class="text-center text-muted py-3">No recent activity.</div>';
                }
            }
        } catch (error) {
            console.error('Error loading overview:', error);
            const listEl = document.getElementById('recent-activity-list');
            if(listEl) listEl.innerHTML = '<div class="text-center text-danger py-3">Failed to load activity.</div>';
        }
    },

    addRecentActivity(title, subtitle, type = null, email = '', subject = '', name = '') {
        const key = this.getRecentActivityKey();
        let recent = JSON.parse(localStorage.getItem(key) || '[]');
        // Remove existing if same title
        recent = recent.filter(i => i.title !== title);
        
        const now = new Date();
        recent.unshift({
            title: title,
            subtitle: subtitle,
            type: type,
            email: email,
            subject: subject,
            name: name,
            date: `${now.getMonth()+1}-${now.getDate()}-${now.getFullYear()} ${now.getHours()}:${String(now.getMinutes()).padStart(2, '0')}`
        });
        
        // Keep only top 5
        if(recent.length > 5) recent = recent.slice(0, 5);
        
        localStorage.setItem(key, JSON.stringify(recent));
    },

    async loadEmails(date = null) {
        const tbody = document.getElementById('emails-table-body');
        if(!tbody) return;
        
        tbody.innerHTML = '<tr><td colspan="4" class="text-center py-4"><div class="spinner-border text-primary" role="status"></div></td></tr>';
        
        try {
            this.emailsData = await api.getUniqueEmails(date);
            // Re-apply sorting/filtering on new data
            this.applyFiltersAndSort();
        } catch(e) {
            tbody.innerHTML = `<tr><td colspan="4" class="text-center text-danger py-4">Error loading data</td></tr>`;
        }
    },

    renderEmailsTable(data) {
        const tbody = document.getElementById('emails-table-body');
        const countSpan = document.getElementById('email-count');
        if(!tbody || !countSpan) return;
        
        countSpan.textContent = data.length.toLocaleString();
        tbody.innerHTML = '';
        
        if(data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="4" class="text-center py-4 text-muted">No emails found matching criteria.</td></tr>';
            return;
        }

        data.forEach(email => {
            const tr = document.createElement('tr');
            tr.className = 'cursor-pointer';
            tr.innerHTML = `
                <td>
                    <div class="d-flex align-items-center gap-3">
                        <div class="avatar-circle bg-primary-subtle text-primary">
                            ${email.name ? email.name.charAt(0).toUpperCase() : '?'}
                        </div>
                        <div>
                            <h6 class="mb-0 fw-semibold">${email.name || email.email}</h6>
                            <small class="text-muted">${email.email}</small>
                        </div>
                    </div>
                </td>
                <td class="text-center">${email.threadCount}</td>
            `;
            tr.addEventListener('click', () => {
                this.addRecentActivity(email.name || email.email, 'Viewed Contact Threads', 'contact', email.email, '', email.name || '');
                this.openEmailDetails(email);
            });
            tbody.appendChild(tr);
        });
    },

    filterTable() {
        this.applyFiltersAndSort();
    },

    async filterByDate() {
        const dateInput = document.getElementById('filterDateInput');
        if (!dateInput) return;
        
        const btn = dateInput.nextElementSibling;
        const origText = btn.innerHTML;
        btn.innerHTML = '<span class="spinner-border spinner-border-sm"></span>';
        btn.disabled = true;
        
        await this.loadEmails(dateInput.value);
        
        btn.innerHTML = origText;
        btn.disabled = false;
    },

    sortTable() {
        this.applyFiltersAndSort();
    },

    applyFiltersAndSort() {
        const emailFilter = (this.filterEmailInput?.value || '').toLowerCase();
        const sortValue = document.getElementById('sortEmailsSelect')?.value || 'threads_desc';
        
        let processed = [...this.emailsData];

        if (emailFilter) {
            processed = processed.filter(item => {
                return item.email.toLowerCase().includes(emailFilter) || (item.name && item.name.toLowerCase().includes(emailFilter));
            });
        }

        if (sortValue === 'threads_desc') {
            processed.sort((a, b) => b.threadCount - a.threadCount);
        } else if (sortValue === 'threads_asc') {
            processed.sort((a, b) => a.threadCount - b.threadCount);
        }
        
        this.renderEmailsTable(processed);
    },

    showToast(title, message, duration = 3000) {
        const container = document.getElementById('toastContainer');
        if (!container) return;
        
        const toastId = 'toast-' + Math.random().toString(36).substr(2, 9);
        const toastHtml = `
            <div id="${toastId}" class="toast align-items-center text-bg-primary border-0" role="alert" aria-live="assertive" aria-atomic="true">
                <div class="d-flex">
                    <div class="toast-body">
                        <strong>${title}</strong><br>
                        ${message}
                    </div>
                    <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
                </div>
            </div>
        `;
        
        container.insertAdjacentHTML('beforeend', toastHtml);
        const toastEl = document.getElementById(toastId);
        const toast = new bootstrap.Toast(toastEl, { delay: duration });
        toast.show();
        
        toastEl.addEventListener('hidden.bs.toast', () => {
            toastEl.remove();
        });
    },

    async openEmailDetails(item) {
        // Guard against bad data
        const contactName = item.name || item.email || '?';
        const contactEmail = item.email || '';
        
        if (!contactEmail) {
            this.showToast('Error', 'No email address found for this contact.', 3000);
            return;
        }

        // Update Offcanvas Header
        document.getElementById('detail-avatar').textContent = contactName.charAt(0).toUpperCase();
        document.getElementById('detail-email').textContent = contactEmail;
        document.getElementById('detail-id').style.display = 'none';
        
        const accordion = document.getElementById('threadsAccordion');
        accordion.innerHTML = '<div class="text-center py-4"><div class="spinner-border text-primary spinner-border-sm" role="status"></div> Loading threads...</div>';
        
        // Show Offcanvas
        const offcanvasEl = document.getElementById('threadsOffcanvas');
        const offcanvas = new bootstrap.Offcanvas(offcanvasEl);
        offcanvas.show();

        try {
            // Load data
            const subjects = await api.getSubjectsByEmail(contactEmail);
            
            // Save for filtering
            this.currentEmailSubjects = subjects;
            this.currentEmail = contactEmail;
            
            // Reset search input
            const searchInput = document.getElementById('offcanvasSearchInput');
            if (searchInput) searchInput.value = '';
            
            this.renderOffcanvasSubjects(subjects, contactEmail);
        } catch (error) {
            accordion.innerHTML = `<div class="alert alert-danger m-3 rounded-3"><i class="bi bi-exclamation-triangle-fill me-2"></i>Failed to load subjects: ${error.message}</div>`;
        }
    },

    renderOffcanvasSubjects(subjects, email) {
        const accordion = document.getElementById('threadsAccordion');
        accordion.innerHTML = '';
        
        if (subjects.length === 0) {
            accordion.innerHTML = '<div class="text-center text-muted py-4">No conversations found.</div>';
            return;
        }
        
        subjects.forEach((sub, idx) => {
            const rawSub = sub.subject || '(No Subject/Body)';
            const displaySubject = rawSub.length > 80 ? rawSub.substring(0, 80) + '...' : rawSub;
            
            const card = document.createElement('div');
            card.className = 'card border mb-2 rounded-3 shadow-sm hover-shadow fade-in cursor-pointer';
            card.style.animationDelay = `${idx * 0.05}s`;
            card.innerHTML = `
                <div class="card-body py-3 d-flex justify-content-between align-items-center">
                    <div style="min-width: 0; flex: 1;">
                        <h6 class="mb-1 fw-bold text-dark text-truncate">${this.escapeHtml(displaySubject)}</h6>
                        <small class="text-muted"><i class="bi bi-clock me-1"></i>Last updated: ${sub.lastDate || 'N/A'}</small>
                    </div>
                    <span class="badge bg-primary rounded-pill px-3 py-2 ms-2 flex-shrink-0">${sub.messages} msgs</span>
                </div>
            `;
            // Use a proper JS click handler — no inline onclick, no string interpolation breakage
            card.addEventListener('click', () => {
                this.openThread(email, sub.subject || '');
            });
            accordion.appendChild(card);
        });
    },

    // HTML escape utility to prevent XSS and broken rendering in template strings
    escapeHtml(str) {
        if (!str) return '';
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    },

    async openThread(email, subject) {
        // Guard against empty params
        if (!email) {
            this.showToast('Error', 'No email address specified.', 3000);
            return;
        }
        
        // Log to recent activity
        this.addRecentActivity(subject || '(No Subject)', `Viewed Thread: ${email}`, 'thread', email, subject, '');

        // Hide offcanvas
        const offcanvasEl = document.getElementById('threadsOffcanvas');
        if (offcanvasEl) {
            const offcanvas = bootstrap.Offcanvas.getInstance(offcanvasEl);
            if (offcanvas) offcanvas.hide();
        }

        app.loadSection('thread-section');
        document.getElementById('thread-subject-title').textContent = subject || '(No Subject)';
        document.getElementById('thread-contact-info').textContent = `Conversation with ${email}`;
        
        const container = document.getElementById('thread-messages-container');
        container.innerHTML = '<div class="text-center p-5"><div class="spinner-border text-primary" role="status"></div><p class="mt-2 text-muted">Loading messages...</p></div>';

        try {
            const messages = await api.getThreadMessages(email, subject);
            
            if (!messages || messages.length === 0) {
                container.innerHTML = '<div class="text-center text-muted py-5"><i class="bi bi-inbox fs-1 d-block mb-3"></i>No messages found for this thread.<br><small>The subject may not match exactly in the database.</small></div>';
                return;
            }
            
            this.renderThreadMessages(messages);
        } catch (error) {
            container.innerHTML = `<div class="alert alert-danger shadow-sm rounded-3 m-3"><i class="bi bi-exclamation-triangle-fill me-2"></i>Failed to load messages: ${error.message}</div>`;
        }
    },

    async searchById() {
        const idInput = document.getElementById('searchIdInput');
        if (!idInput) return;
        const id = idInput.value.trim();
        if (!id) return;

        // Visual feedback
        const btn = idInput.nextElementSibling;
        const origText = btn.innerHTML;
        btn.innerHTML = '<span class="spinner-border spinner-border-sm"></span>';
        btn.disabled = true;

        try {
            const messages = await api.searchById(id);
            // Hide offcanvas if open
            const offcanvasEl = document.getElementById('threadsOffcanvas');
            const offcanvas = bootstrap.Offcanvas.getInstance(offcanvasEl);
            if (offcanvas) offcanvas.hide();

            // Open thread section and mock headers
            app.loadSection('thread-section');
            document.getElementById('thread-subject-title').textContent = `Direct Database Match (ID: ${id})`;
            document.getElementById('thread-contact-info').textContent = messages[0].subject || 'Specific Document Search';
            
            this.renderThreadMessages(messages);
            
            // Clear input after success
            idInput.value = '';
        } catch (error) {
            alert(`Search Failed: ${error.message}`);
        } finally {
            btn.innerHTML = origText;
            btn.disabled = false;
        }
    },

    showEmailDetails(msg) {
        // Hide offcanvas if open
        const offcanvasEl = document.getElementById('threadsOffcanvas');
        if (offcanvasEl) {
            const offcanvas = bootstrap.Offcanvas.getInstance(offcanvasEl);
            if (offcanvas) offcanvas.hide();
        }

        // Open thread section and set headers
        app.loadSection('thread-section');
        document.getElementById('thread-subject-title').textContent = msg.subject || 'Search Result';
        document.getElementById('thread-contact-info').textContent = `From: ${msg.from_header || msg.from || 'Unknown'}`;
        
        // Reconstruct message array since renderThreadMessages expects array
        const messages = [msg];
        
        this.renderThreadMessages(messages);
    },

    formatEmailBody(text) {
        if (!text) return '<em class="text-muted">No content</em>';
        
        // 1. Sanitization: Escape HTML to prevent XSS
        let f = text.replace(/</g, '&lt;').replace(/>/g, '&gt;');
        
        // 2. Sentence Boundaries: Restore natural flow for continuous text
        f = f.replace(/([a-z]\.)\s+([A-Z])/g, '$1</p><p>$2');
        
        // Wrap everything in a paragraph tag initially
        f = '<p>' + f + '</p>';
        
        // 3. Universal Meta-Extractor: Highlight key-value patterns
        // We use a <p> tag instead of a <div> so that we don't worry about unclosed divs breaking layout
        // Matches labels like "Status: " (capitalized word + colon)
        f = f.replace(/(?<!https?)([A-Z][a-zA-Z\s]+):\s/g, '</p><p class="mb-1"><strong class="text-primary">$1:</strong> ');
        
        // 4. Clean up raw table headers
        f = f.replace(/(Lead\(s\)\s+.*?Mail id|Lead\(s\)\s+.*?Tools|id created_time.*?city)/gi, '</p><h5 class="mt-5 mb-4 fw-bold border-bottom pb-2 text-dark"><i class="bi bi-person-lines-fill me-2 text-primary"></i>Captured Leads</h5><p>');
        
        // 5. Core Data Zone: Parse Lead Rows universally
        const leadRowRegex = /(\d{10,})\s+(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{4})\s+(.*?)(?=\d{10,}\s+\d{4}-\d{2}-\d{2}T|<\/p>|$)/gi;
        
        f = f.replace(leadRowRegex, (match, id, date, details) => {
            let formattedDetails = details;
            
            // Enrich details with clickable links
            formattedDetails = formattedDetails.replace(/([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})/g, '<a href="mailto:$1" class="text-decoration-none fw-medium text-primary"><i class="bi bi-envelope me-1"></i>$1</a>');
            formattedDetails = formattedDetails.replace(/(\+?\d{10,14})/g, '<span class="text-success fw-medium"><i class="bi bi-telephone-fill small me-1"></i>$1</span>');
            
            return `</p>
            <div class="card border-0 shadow-sm mb-4 bg-white">
                <div class="card-body p-4">
                    <div class="text-dark lh-lg" style="font-size: 0.95rem;">
                        ${formattedDetails}
                    </div>
                </div>
            </div><p>
            `;
        });
        
        // 6. Signature/Footer styling
        f = f.replace(/(Thanks and Regards,|Regards,|Thanks,)(.*)<\/p>$/i, '</p><div class="mt-4 pt-3 border-top text-muted"><p>$1$2</p></div>');
        
        // 7. Final Cleanup: Remove empty tags
        f = f.replace(/<p>\s*<\/p>/g, '');
        
        return `<div class="email-narrative-view" style="font-size: 1rem; line-height: 1.8;">${f}</div>`;
    },

    formatTimeForAccordion(timeStr) {
        if (!timeStr) return 'N/A';
        // If it already has AM/PM, just return it
        if (timeStr.toLowerCase().includes('am') || timeStr.toLowerCase().includes('pm')) {
            return timeStr.toUpperCase();
        }
        
        // Otherwise, see if we can parse it to 12-hour AM/PM if it's <= 12
        const parts = timeStr.split(':');
        if(parts.length >= 2) {
            let h = parseInt(parts[0], 10);
            let m = parts[1];
            if(!isNaN(h)) {
                if (h > 12) {
                    return timeStr; // Keep 24-hour format if > 12
                } else {
                    let suffix = h >= 12 ? ' PM' : ' AM';
                    let displayH = h === 0 ? 12 : h;
                    return `${displayH}:${m}${suffix}`;
                }
            }
        }
        return timeStr;
    },

    renderThreadMessages(messages) {
        const container = document.getElementById('thread-messages-container');
        
        if (messages.length === 0) {
            container.innerHTML = '<div class="text-center text-muted py-5"><i class="bi bi-inbox fs-1 d-block mb-3"></i>No messages found.</div>';
            return;
        }

        let html = '<div class="accordion custom-accordion" id="threadMessagesAccordion">';
        messages.forEach((msg, index) => {
            // Summary variables for header
            const msgDate = msg.date || 'Unknown Date';
            const msgTime = this.formatTimeForAccordion(msg.time);
            const msgSubject = msg.subject || 'No Subject';
            const msgType = msg.type || 'Unknown';
            const collapseId = `collapseMessage${index}`;
            const headingId = `headingMessage${index}`;

            // Apply structural formatting to the body
            const formattedBody = this.formatEmailBody(msg.mail_body);
            
            // Generate Key-Value pairs for all other keys in a 3-column grid
            let keysHtml = '<div class="row g-2 mb-3">';
            for (const [key, value] of Object.entries(msg)) {
                if (key === 'mail_body' || key === '_id') continue;
                
                // Format the value safely
                let displayValue = value;
                if (value === null || value === undefined || value === '') {
                    displayValue = '<em class="text-muted">Empty</em>';
                } else if (typeof value === 'object') {
                    displayValue = JSON.stringify(value);
                }
                
                keysHtml += `
                    <div class="col-md-6 col-lg-4">
                        <div class="p-3 border rounded bg-white h-100">
                            <div class="small text-muted fw-bold text-uppercase mb-2" style="font-size: 0.75rem; letter-spacing: 0.5px;">${key.replace(/_/g, ' ')}</div>
                            <div class="text-break text-dark fw-medium" style="font-size: 0.95rem;">${displayValue}</div>
                        </div>
                    </div>
                `;
            }
            keysHtml += '</div>';

            html += `
                <div class="accordion-item border rounded-3 mb-3 shadow-sm bg-white overflow-hidden">
                    <h2 class="accordion-header" id="${headingId}">
                        <button class="accordion-button collapsed py-3 px-4 bg-light-subtle" type="button" data-bs-toggle="collapse" data-bs-target="#${collapseId}" aria-expanded="false" aria-controls="${collapseId}">
                            <div class="d-flex flex-wrap w-100 align-items-center gap-4 pe-3">
                                <div class="text-muted" style="min-width: 100px;">
                                    <i class="bi bi-calendar3 me-2"></i><span class="fw-semibold">${msgDate}</span>
                                </div>
                                <div class="text-muted" style="min-width: 90px;">
                                    <i class="bi bi-clock me-2"></i><span class="fw-semibold">${msgTime}</span>
                                </div>
                                <div class="flex-grow-1 text-truncate fw-bold text-dark fs-6" style="max-width: 50%;">
                                    ${msgSubject}
                                </div>
                                <div>
                                    <span class="badge ${msgType.toLowerCase() === 'receive' ? 'bg-success-subtle text-success' : 'bg-primary-subtle text-primary'} border rounded-pill px-3 py-1">
                                        <i class="bi bi-tag-fill me-1"></i>${msgType.toUpperCase()}
                                    </span>
                                </div>
                            </div>
                        </button>
                    </h2>
                    <div id="${collapseId}" class="accordion-collapse collapse" aria-labelledby="${headingId}" data-bs-parent="#threadMessagesAccordion">
                        <div class="accordion-body p-4 bg-light">
                            
                            <!-- Dynamic Keys Grid -->
                            ${keysHtml}

                            <!-- Mail Body -->
                            <div class="card mt-4 border-0 shadow-sm rounded-4 overflow-hidden">
                                <div class="card-header bg-white border-bottom py-3">
                                    <div class="small text-muted fw-bold text-uppercase" style="font-size: 0.75rem; letter-spacing: 0.5px;">Mail Body</div>
                                </div>
                                <div class="card-body p-4 bg-white text-dark text-break" style="font-size: 0.95rem; line-height: 1.6;">
                                    ${formattedBody}
                                </div>
                            </div>
                            
                        </div>
                    </div>
                </div>
            `;
        });
        html += '</div>';
        container.innerHTML = html;
    },



    debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    }
};
