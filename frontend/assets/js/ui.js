// ==========================================================================
// MailLens UI Logic (Tables, Modals, Theming)
// ==========================================================================

const ui = {
    emailsData: [], // Cache for filtering
    directoryData: [],
    currentDirectoryPage: 1,
    contactBookData: [],
    currentContactBookPage: 1,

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

    async loadDirectory() {
        const container = document.getElementById('directory-contacts-container');
        if (!container) return;
        
        // Bind toggle buttons
        if (!this._directoryTogglesBound) {
            const byMail = document.getElementById('viewByMail');
            const byContact = document.getElementById('viewByContact');
            if (byMail && byContact) {
                byMail.addEventListener('change', () => this.loadDirectory());
                byContact.addEventListener('change', () => this.loadDirectory());
                this._directoryTogglesBound = true;
            }
        }
        
        const byContactBtn = document.getElementById('viewByContact');
        const viewMode = byContactBtn && byContactBtn.checked ? 'contact' : 'mail';
        
        container.innerHTML = '<div class="text-center p-5"><div class="spinner-border text-primary" role="status"></div></div>';
        
        try {
            const contacts = await api.getDirectoryContacts(viewMode);
            this.renderDirectoryContacts(contacts, viewMode);
        } catch (e) {
            container.innerHTML = `<div class="alert alert-danger text-center">Failed to load directory: ${e.message}</div>`;
        }
    },

    parseContactsFromItem(item) {
        const mailBodies = item.mail_bodies || [];
        const parsedContacts = [];
        const seen = new Set();
        const leadRegex = /\b(\d{14,})\s+(\d{4}-\d{2}-\d{2}T[^\s]+)\s+([\s\S]*?)(?=\b\d{14,}\s+\d{4}-\d{2}-\d{2}T|$)/g;

        mailBodies.forEach(bodyText => {
            const leads = [...(bodyText || '').matchAll(leadRegex)];
            leads.forEach(leadMatch => {
                const rest = leadMatch[3];
                let phone = '';
                let email = '';
                const phoneMatch = rest.match(/(?:(?:Phone|Mobile|Tel|Contact)\s*[:-]?\s*)?(\+?(?:[0-9][\s\-()]*){9,15})/i);
                const emailMatch = rest.match(/(?:(?:Email|Mail ID|Mail)\s*[:-]?\s*)?([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})/i);
                
                let nameEndIdx = Infinity;
                
                if (phoneMatch) {
                    phone = phoneMatch[1].replace(/[^\d+]/g, '');
                    nameEndIdx = Math.min(nameEndIdx, phoneMatch.index);
                }
                
                if (emailMatch) {
                    email = emailMatch[1];
                    nameEndIdx = Math.min(nameEndIdx, emailMatch.index);
                }
                
                let name = "";
                if (nameEndIdx !== Infinity && nameEndIdx > 0) {
                    name = rest.substring(0, nameEndIdx).trim();
                } else if (rest.length > 0 && nameEndIdx === Infinity) {
                    name = rest.trim();
                }
                
                name = name.replace(/^(?:Name|Full Name|First Name|Lead Name|Customer)\s*[:-]?\s*/i, '');
                name = name.replace(/[:;\-]+$/, '').trim();
                if (name && name.length > 50) name = name.substring(0, 50) + '...';
                
                const key = `${name.toLowerCase()}|${phone}|${email.toLowerCase()}`;
                if (!seen.has(key) && (name || phone || email)) {
                    seen.add(key);
                    parsedContacts.push({ name, phone, email });
                }
            });
            
            // Fallback for non-IndiaMart emails
            if (leads.length === 0 && bodyText) {
                const phoneRegex = /(?:(?:Phone|Mobile|Mob|Tel|Telephone|Cell|Contact|WhatsApp|Direct|Ext|Extension(?:\s*Number)?)\s*[:-]?\s*)(\+?[\d\s\-()]{9,20})|(\+\d{7,18})|(\(\d{2,4}\)[\s\-]?\d{3,10})|\b(\d{3}[\s\-]\d{3}[\s\-]\d{4}|\d{5}[\s\-]\d{5})\b/gi;
                const emailRegex = /\b([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})\b/gi;
                
                const phoneMatches = [...bodyText.matchAll(phoneRegex)];
                const emailMatches = [...bodyText.matchAll(emailRegex)];
                
                const phones = [];
                for (const m of phoneMatches) {
                    const raw = m[1] || m[2] || m[3] || m[4];
                    if (raw) {
                        const cleaned = raw.replace(/[^\d+]/g, '');
                        if (cleaned.replace('+', '').length >= 9 && cleaned.replace('+', '').length <= 15) {
                            phones.push(cleaned);
                        }
                    }
                }
                const uniquePhones = [...new Set(phones)];
                
                const emails = [];
                for (const m of emailMatches) {
                    const em = m[1].toLowerCase();
                    if (!em.includes('sentry.io') && !em.includes('w3.org')) {
                        emails.push(m[1]);
                    }
                }
                const uniqueEmails = [...new Set(emails)];
                
                // Name extraction
                let extractedName = null;
                const nameRegex = /\b(?:Name|Full Name|First Name|Client\/Person Name|Lead Name|Customer)\s*[:-]?\s*([A-Z][a-zA-Z\s]{2,40}?)(?=\s*(?:Phone|Mobile|Mob|Tel|Email|Date|Project|Company|Remarks|$))/gi;
                const nameMatches = [...bodyText.matchAll(nameRegex)];
                if (nameMatches.length > 0 && nameMatches[0][1]) {
                    extractedName = nameMatches[0][1].trim();
                }
                
                const maxCount = Math.max(uniquePhones.length, uniqueEmails.length);
                if (maxCount > 0) {
                    let senderName = extractedName || "";
                    if (maxCount === 1 && !extractedName) {
                        senderName = item.name || (item.from_header ? item.from_header.split('@')[0] : "Unknown");
                    }
                    if (senderName.includes('<')) senderName = senderName.split('<')[0].trim();
                    senderName = senderName.replace(/["']/g, '');
                    
                    for (let i = 0; i < maxCount; i++) {
                        const p = uniquePhones[i] || '';
                        const e = uniqueEmails[i] || '';
                        const key = `${senderName.toLowerCase()}|${p}|${e.toLowerCase()}`;
                        if (!seen.has(key)) {
                            seen.add(key);
                            parsedContacts.push({ name: senderName, phone: p, email: e });
                        }
                    }
                }
            }
        });
        return parsedContacts;
    },

    renderDirectoryContacts(data) {
        // Pre-parse all contacts for searching and sorting
        this.directoryData = data.map(item => {
            item.parsedContacts = this.parseContactsFromItem(item);
            item.contactCount = item.parsedContacts.length;
            return item;
        });
        
        this.directorySearchTerm = '';
        this.directorySort = 'contact-desc';
        
        // Bind search and sort elements
        const searchInput = document.getElementById('dirSearchInput');
        const sortSelect = document.getElementById('dirSortSelect');
        
        if (searchInput && !this._dirSearchBound) {
            searchInput.addEventListener('input', (e) => {
                this.directorySearchTerm = e.target.value.toLowerCase();
                this.applyDirectoryFiltersAndSort();
            });
            this._dirSearchBound = true;
        }
        
        if (sortSelect && !this._dirSortBound) {
            sortSelect.addEventListener('change', (e) => {
                this.directorySort = e.target.value;
                this.applyDirectoryFiltersAndSort();
            });
            this._dirSortBound = true;
        }
        
        // set default select to contact-desc
        if (sortSelect) sortSelect.value = 'contact-desc';
        
        this.applyDirectoryFiltersAndSort();
    },



    exportSubjectContacts(indexStr) {
        const index = parseInt(indexStr);
        const data = this.currentDirectoryContacts[index];
        if (!data || !data.contacts || data.contacts.length === 0) {
            alert("No contacts to export.");
            return;
        }

        // Clean subject name for filename
        const cleanSubject = (data.subject || 'subject').replace(/[^a-z0-9]/gi, '_').toLowerCase();
        let cleanSender = (data.fromHeader || 'sender').split('@')[0].replace(/[^a-z0-9]/gi, '_').toLowerCase();
        const filename = `${cleanSender}_${cleanSubject}.csv`;

        const headers = ['Full Name', 'Phone Number', 'Email'];
        const csvRows = [headers.map(h => `"${h}"`).join(',')];

        data.contacts.forEach(contact => {
            const row = [
                contact.name || '',
                contact.phone || '',
                contact.email || ''
            ];
            const escapedRow = row.map((val, idx) => {
                let strVal = String(val).replace(/"/g, '""');
                if (idx === 1 && strVal) strVal = "	" + strVal;
                return `"${strVal}"`;
            });
            csvRows.push(escapedRow.join(','));
        });

        const csvString = csvRows.join('\n');
        const blob = new Blob([csvString], { type: 'text/csv;charset=utf-8;' });
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.setAttribute('download', filename);
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    },

    exportDirectory(format) {
        const data = this.filteredDirectoryData || this.directoryData || [];
        if (data.length === 0) {
            alert("No data to export.");
            return;
        }

        // Build flat array of objects for exporting
        const exportRows = [];
        data.forEach(item => {
            const subject = item.subject || 'No Subject';
            const sender = item.from_header || 'Unknown';
            const datetime = (item.date || '') + (item.time ? ' ' + item.time : '');
            
            if (item.parsedContacts && item.parsedContacts.length > 0) {
                item.parsedContacts.forEach(contact => {
                    exportRows.push({
                        "Subject": subject,
                        "Sender": sender,
                        "Date/Time": datetime,
                        "Full Name": contact.name || '',
                        "Phone Number": contact.phone || '',
                        "Email": contact.email || ''
                    });
                });
            } else {
                // Export row even if no contacts found, just leave contact fields blank
                exportRows.push({
                    "Subject": subject,
                    "Sender": sender,
                    "Date/Time": datetime,
                    "Full Name": '',
                    "Phone Number": '',
                    "Email": ''
                });
            }
        });

        if (format === 'csv') {
            const headers = Object.keys(exportRows[0]);
            const csvRows = [
                headers.map(h => `"${h}"`).join(',')
            ];
            
            exportRows.forEach(row => {
                const values = headers.map(header => {
                    const val = (row[header] === null || row[header] === undefined) ? '' : String(row[header]);
                    let strVal = val.replace(/"/g, '""');
                    if (header === 'Phone Number' && strVal) {
                        strVal = "	" + strVal;
                    }
                    return `"${strVal}"`;
                });
                csvRows.push(values.join(','));
            });
            
            const csvString = csvRows.join('\n');
            const blob = new Blob([csvString], { type: 'text/csv;charset=utf-8;' });
            const url = URL.createObjectURL(blob);
            const link = document.createElement('a');
            link.href = url;
            link.setAttribute('download', 'directory_export.csv');
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
        } else if (format === 'xlsx') {
            if (typeof XLSX === 'undefined') {
                alert("Excel export library is still loading or failed to load. Please try again.");
                return;
            }
            const worksheet = XLSX.utils.json_to_sheet(exportRows);
            const workbook = XLSX.utils.book_new();
            XLSX.utils.book_append_sheet(workbook, worksheet, "Directory Contacts");
            XLSX.writeFile(workbook, "directory_export.xlsx");
        }
    },

    applyDirectoryFiltersAndSort() {
        if (!this.directoryData) return;
        
        let filtered = this.directoryData;
        
        // Apply Search
        if (this.directorySearchTerm) {
            filtered = filtered.filter(item => {
                const subj = (item.subject || '').toLowerCase();
                const frm = (item.from_header || '').toLowerCase();
                return subj.includes(this.directorySearchTerm) || frm.includes(this.directorySearchTerm);
            });
        }
        
        // Apply Sort
        filtered.sort((a, b) => {
            if (this.directorySort === 'contact-desc') {
                return b.contactCount - a.contactCount;
            } else if (this.directorySort === 'contact-asc') {
                return a.contactCount - b.contactCount;
            } else if (this.directorySort === 'date-asc') {
                const dateA = new Date((a.date||'') + ' ' + (a.time||''));
                const dateB = new Date((b.date||'') + ' ' + (b.time||''));
                return dateA - dateB;
            } else { // default: date-desc
                const dateA = new Date((a.date||'') + ' ' + (a.time||''));
                const dateB = new Date((b.date||'') + ' ' + (b.time||''));
                return dateB - dateA;
            }
        });
        
        this.filteredDirectoryData = filtered;
        this.currentDirectoryPage = 1;
        this.renderDirectoryPage();
    },

    changeDirectoryPage(newPage) {
        if (!this.directoryData) return;
        const totalPages = Math.ceil((this.filteredDirectoryData || this.directoryData).length / 25);
        if (newPage < 1 || newPage > totalPages) return;
        this.currentDirectoryPage = newPage;
        this.renderDirectoryPage();
    },

    renderDirectoryPage() {
        const container = document.getElementById('directory-contacts-container');
        if(!container) return;
        
        const data = this.filteredDirectoryData || this.directoryData || [];
        const countSpan = document.getElementById('directory-count');
        if(countSpan) countSpan.textContent = data.length.toLocaleString();
        
        if(data.length === 0) {
            container.innerHTML = '<div class="text-center py-5 text-muted">No contacts found in the database.</div>';
            return;
        }

        const pageSize = 25;
        const totalPages = Math.ceil(data.length / pageSize);
        const startIndex = (this.currentDirectoryPage - 1) * pageSize;
        const endIndex = Math.min(startIndex + pageSize, data.length);
        const pageData = data.slice(startIndex, endIndex);

        let html = `
            <div class="alert alert-info mb-3 small shadow-sm rounded-3">
                <i class="bi bi-info-circle me-2"></i>
                <strong>UI Guidelines:</strong> 
                <ul>
                    <li>Empty or missing fields remain blank to preserve the rigid column schema gracefully.</li>
                    <li>Navigation: Use the pagination controls below the table to move between pages. The table updates instantly.</li>
                    <li>The layout strictly maintains exactly 25 rows per page for consistent readability.</li>
                    <li>Click on any subject row below to open the contacts in a separate popup window.</li>
                </ul>
            </div>
            <div class="card bg-dark border-secondary shadow-sm mb-4">
                <div class="card-body p-3">
                    <h5 class="card-title text-white mb-3">Directory by Subject</h5>
                    <div class="list-group" id="directoryList">
        `;
        
        this.currentDirectoryContacts = {};
        
        pageData.forEach((item, index) => {
            const subject = item.subject || 'No Subject';
            const fromHeader = item.from_header || 'Unknown';
            const datetime = (item.date || '') + (item.time ? ' ' + item.time : '');
            const parsedContacts = item.parsedContacts || [];

            this.currentDirectoryContacts[index] = { subject, fromHeader, contacts: parsedContacts };
            
            let contactsTableHtml = '';
            if (parsedContacts.length > 0) {
                contactsTableHtml = `
                    <div class="table-responsive m-0">
                        <table class="table table-dark table-hover table-striped mb-0" style="font-size: 0.95rem;">
                            <thead class="table-active">
                                <tr>
                                    <th>Full Name</th>
                                    <th>Phone Number</th>
                                    <th>
                                        <div class="d-flex justify-content-between align-items-center">
                                            <span>Email</span>
                                            <button class="btn btn-sm btn-outline-success py-0 px-2" onclick="event.preventDefault(); event.stopPropagation(); ui.exportSubjectContacts('${index}')" title="Export these contacts to CSV">
                                                <i class="bi bi-download me-1"></i> Export
                                            </button>
                                        </div>
                                    </th>
                                </tr>
                            </thead>
                            <tbody>
                `;
                parsedContacts.forEach(contact => {
                    const nameStr = contact.name ? this.escapeHtml(contact.name) : '';
                    const phoneStr = contact.phone ? `<a href="tel:${contact.phone}" class="text-success text-decoration-none fw-bold">${this.escapeHtml(contact.phone)}</a>` : '';
                    const emailStr = contact.email ? `<a href="mailto:${contact.email}" class="text-info text-decoration-none">${this.escapeHtml(contact.email)}</a>` : '';
                    
                    contactsTableHtml += `
                        <tr>
                            <td class="fw-medium text-white">${nameStr}</td>
                            <td>${phoneStr}</td>
                            <td>${emailStr}</td>
                        </tr>
                    `;
                });
                contactsTableHtml += `
                            </tbody>
                        </table>
                    </div>
                `;
            } else {
                contactsTableHtml = `
                    <div class="p-4 text-center text-muted d-flex flex-column align-items-center justify-content-center">
                        <i class="bi bi-person-x display-6 mb-2 text-secondary"></i>
                        <h6 class="text-white mt-2">No Contacts Found</h6>
                        <small>No valid contact information could be extracted from this subject's emails.</small>
                    </div>
                `;
            }

            html += `
                <a data-bs-toggle="collapse" href="#collapse-dir-${index}" class="list-group-item list-group-item-action bg-dark text-light border-secondary py-3 mb-2 rounded-3 shadow-sm directory-subject-row" style="border-radius: 0.5rem !important; cursor: pointer;">
                    <div class="d-flex w-100 justify-content-between align-items-center">
                        <div>
                            <span class="me-3 text-muted small"><i class="bi bi-calendar3 me-1 text-primary"></i> ${this.escapeHtml(datetime)}</span>
                            <span class="me-3 text-info small"><i class="bi bi-person-badge me-1"></i> ${this.escapeHtml(fromHeader)}</span>
                            <span class="fw-bold text-white d-block mt-2" style="font-size: 1.1rem;">${this.escapeHtml(subject)}</span>
                        </div>
                        <span class="badge bg-primary rounded-pill px-3 py-2 ms-3 shadow-sm"><i class="bi bi-people-fill me-1"></i> ${parsedContacts.length} Contacts <i class="bi bi-chevron-down ms-1"></i></span>
                    </div>
                </a>
                <div class="collapse mb-3" id="collapse-dir-${index}">
                    <div class="card card-body bg-dark border-secondary shadow-sm p-0 overflow-hidden">
                        ${contactsTableHtml}
                    </div>
                </div>
            `;
        });
        
        html += `
                    </div>
                </div>
            </div>
            
            <div class="d-flex justify-content-between align-items-center mt-3 p-2 bg-dark rounded-3 shadow-sm border border-secondary">
                <small class="text-muted ms-2">Showing <strong class="text-white">${startIndex + 1}</strong> to <strong class="text-white">${endIndex}</strong> of <strong class="text-white">${data.length}</strong> entries</small>
                <nav>
                    <ul class="pagination pagination-sm mb-0 me-2" data-bs-theme="dark">
                        <li class="page-item ${this.currentDirectoryPage === 1 ? 'disabled' : ''}">
                            <a class="page-link cursor-pointer bg-dark border-secondary text-white" onclick="ui.changeDirectoryPage(${this.currentDirectoryPage - 1})">Previous</a>
                        </li>
        `;
        
        let startPage = Math.max(1, this.currentDirectoryPage - 2);
        let endPage = Math.min(totalPages, startPage + 4);
        if (endPage - startPage < 4) {
            startPage = Math.max(1, endPage - 4);
        }
        
        for (let i = startPage; i <= endPage; i++) {
            html += `
                <li class="page-item ${this.currentDirectoryPage === i ? 'active' : ''}">
                    <a class="page-link cursor-pointer ${this.currentDirectoryPage === i ? 'bg-primary border-primary' : 'bg-dark border-secondary text-white'}" onclick="ui.changeDirectoryPage(${i})">${i}</a>
                </li>
            `;
        }
        
        html += `
                        <li class="page-item ${this.currentDirectoryPage === totalPages ? 'disabled' : ''}">
                            <a class="page-link cursor-pointer bg-dark border-secondary text-white" onclick="ui.changeDirectoryPage(${this.currentDirectoryPage + 1})">Next</a>
                        </li>
                    </ul>
                </nav>
            </div>
        `;
        container.innerHTML = html;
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

    formatEmailBody(text, fromHeader = 'Unknown Sender') {
        if (!text) return '<em class="text-muted">No content</em>';
        
        // Simple sanitization: Escape HTML to prevent XSS
        let f = text.replace(/</g, '&lt;').replace(/>/g, '&gt;');
        
        // Universal Lead Table Parser
        // Matches: ID (14+ digits) space Date (ISO-like) space (rest until next ID or end)
        const leadRegex = /\b(\d{14,})\s+(\d{4}-\d{2}-\d{2}T[^\s]+)\s+([\s\S]*?)(?=\b\d{14,}\s+\d{4}-\d{2}-\d{2}T|$)/g;
        const leads = [...f.matchAll(leadRegex)];
        if (leads.length > 0) {
            // Clean up "Leads Count: ..." header before inserting table
            f = f.replace(/Leads Count:\s*\d+\s+Lead\(s\).*?(?=\b\d{14,}\s+\d{4}-\d{2}-\d{2}T)/g, '');
            
            let tableHtml = `
                <div class="card bg-dark border-secondary mt-4 mb-4">
                    <div class="card-header border-secondary d-flex justify-content-between align-items-center">
                        <span class="fw-bold text-white"><i class="bi bi-person-lines-fill me-2 text-primary"></i>Lead Details</span>
                        <span class="badge bg-primary rounded-pill">${leads.length} Leads</span>
                    </div>
                    <div class="table-responsive">
                        <table class="table table-dark table-hover table-striped mb-0" style="font-size: 0.9rem;">
                            <thead class="table-active">
                                <tr>
                                    <th>Full Name</th>
                                    <th>Phone Number</th>
                                    <th>
                                        <div class="d-flex justify-content-between align-items-center">
                                            <span>Email</span>
                                            <button class="btn btn-sm btn-outline-success py-0 px-2" onclick="event.preventDefault(); event.stopPropagation(); ui.exportSubjectContacts('${index}')" title="Export these contacts to CSV">
                                                <i class="bi bi-download me-1"></i> Export
                                            </button>
                                        </div>
                                    </th>
                                </tr>
                            </thead>
                            <tbody>
            `;
            
            let isFirst = true;
            
            f = f.replace(leadRegex, (match, id, dateStr, rest) => {
                let phone = '';
                let email = '';
                const phoneMatch = rest.match(/(?:(?:Phone|Mobile|Tel|Contact)\s*[:-]?\s*)?(\+?(?:[0-9][\s\-()]*){9,15})/i);
                const emailMatch = rest.match(/(?:(?:Email|Mail ID|Mail)\s*[:-]?\s*)?([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})/i);
                
                let nameEndIdx = Infinity;
                let leadDataEndIdx = 0;
                
                if (phoneMatch) {
                    phone = phoneMatch[1].replace(/[^\d+]/g, '');
                    nameEndIdx = Math.min(nameEndIdx, phoneMatch.index);
                    leadDataEndIdx = Math.max(leadDataEndIdx, phoneMatch.index + phoneMatch[0].length);
                }
                
                if (emailMatch) {
                    email = emailMatch[1];
                    nameEndIdx = Math.min(nameEndIdx, emailMatch.index);
                    leadDataEndIdx = Math.max(leadDataEndIdx, emailMatch.index + emailMatch[0].length);
                }
                
                let name = "";
                if (nameEndIdx !== Infinity && nameEndIdx > 0) {
                    name = rest.substring(0, nameEndIdx).trim();
                } else if (rest.length > 0 && nameEndIdx === Infinity) {
                    name = rest.trim();
                    leadDataEndIdx = rest.length;
                }
                
                name = name.replace(/^(?:Name|Full Name|First Name|Lead Name|Customer)\s*[:-]?\s*/i, '');
                name = name.replace(/[:;\-]+$/, '').trim();
                if (name && name.length > 50) name = name.substring(0, 50) + '...';
                
                let formattedDate = dateStr;
                try {
                    formattedDate = new Date(dateStr).toLocaleString();
                } catch(e) {}
                
                const trailingText = rest.substring(leadDataEndIdx);
                
                tableHtml += `
                    <tr>
                        <td class="fw-medium text-white">${this.escapeHtml(name)}</td>
                        <td>${phone ? `<a href="tel:${phone}" class="text-success text-decoration-none">${this.escapeHtml(phone)}</a>` : ''}</td>
                        <td>${email ? `<a href="mailto:${email}" class="text-info text-decoration-none">${this.escapeHtml(email)}</a>` : ''}</td>
                    </tr>
                `;
                
                if (isFirst) {
                    isFirst = false;
                    return `</p>__LEADS_TABLE_PLACEHOLDER__<p>${trailingText}`;
                }
                return trailingText;
            });
            
            tableHtml += `</tbody></table></div></div>`;
            return tableHtml;
        }

        // Sentence Boundaries: Restore natural flow for continuous text
        f = f.replace(/([a-z]\.)\s+([A-Z])/g, '$1</p><p>$2');
        
        // Wrap in paragraph
        f = '<p>' + f + '</p>';
        
        // Highlight key-value patterns
        f = f.replace(/(?<!https?)([A-Z][a-zA-Z\s]+):\s/g, '</p><p class="mb-1"><strong class="text-primary">$1:</strong> ');
        
        // Signature/Footer styling
        f = f.replace(/(Thanks and Regards,|Regards,|Thanks,)(.*)<\/p>$/i, '</p><div class="mt-4 pt-3 border-top text-muted"><p>$1$2</p></div>');
        
        // Remove empty tags
        f = f.replace(/<p>\s*<\/p>/g, '');
        
        return `<div class="email-narrative-view" style="font-size: 1rem; line-height: 1.8;">${f}</div>`;
    },

    renderContactCards(contacts) {
        if (!contacts || contacts.length === 0) return '';
        
        let html = '<h6 class="fw-bold text-dark mb-3"><i class="bi bi-people-fill me-2 text-primary"></i>Contacts</h6>';
        html += '<div class="row g-2 mb-3">';
        
        contacts.forEach(contact => {
            const name = contact.name || contact.email || 'Unknown';
            const email = contact.email || '';
            const phones = contact.phones || [];
            const role = contact.role || '';
            const company = contact.company_name || '';
            
            html += `
                <div class="col-md-6 col-lg-4">
                    <div class="card border-0 shadow-sm h-100">
                        <div class="card-body p-3">
                            <div class="d-flex align-items-center mb-2">
                                <div class="avatar-circle bg-primary-subtle text-primary me-2 fw-bold" style="width: 36px; height: 36px; font-size: 0.85rem;">
                                    ${name.charAt(0).toUpperCase()}
                                </div>
                                <div>
                                    <div class="fw-bold text-dark" style="font-size: 0.9rem;">${this.escapeHtml(name)}</div>
                                    ${role ? `<small class="text-muted">${this.escapeHtml(role)}</small>` : ''}
                                </div>
                            </div>
                            ${company ? `<div class="mb-1"><small class="text-muted"><i class="bi bi-building me-1"></i>${this.escapeHtml(company)}</small></div>` : ''}
                            ${email ? `<div class="mb-1"><a href="mailto:${email}" class="text-decoration-none text-primary" style="font-size: 0.85rem;"><i class="bi bi-envelope me-1"></i>${email}</a></div>` : ''}
                            ${phones.length > 0 ? phones.map(p => `<div><span class="text-success" style="font-size: 0.85rem;"><i class="bi bi-telephone-fill me-1"></i>${this.escapeHtml(p)}</span></div>`).join('') : ''}
                        </div>
                    </div>
                </div>
            `;
        });
        
        html += '</div>';
        return html;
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
            const msgTime = msg.time || '';
            const msgSubject = msg.subject || 'No Subject';
            const msgType = msg.folder_type || msg.type || 'Unknown';
            const collapseId = `collapseMessage${index}`;
            const headingId = `headingMessage${index}`;

            // Simple body formatting (no regex parsing)
            const formattedBody = this.formatEmailBody(msg.body || msg.mail_body, msg.from_header);
            
            // Render contact cards from structured data (no regex!)
            const contactCardsHtml = this.renderContactCards(msg.contacts);
            
            // Generate Key-Value pairs for metadata in a 3-column grid
            const skipKeys = new Set(['body', 'mail_body', '_id', 'contacts', 'involved_contacts']);
            let keysHtml = '<div class="row g-2 mb-3">';
            for (const [key, value] of Object.entries(msg)) {
                if (skipKeys.has(key)) continue;
                
                // Format the value safely
                let displayValue = value;
                if (value === null || value === undefined || value === '') {
                    displayValue = '<em class="text-muted">Empty</em>';
                } else if (Array.isArray(value)) {
                    displayValue = value.join(', ');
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
                            
                            <!-- Contact Cards (from structured data) -->
                            ${contactCardsHtml}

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



    async loadContactBook() {
        const container = document.getElementById('contact-book-list-container');
        const ownerEmailEl = document.getElementById('contact-book-owner-email');
        if(!container) return;
        
        container.innerHTML = '<div class="text-center py-4"><div class="spinner-border text-primary" role="status"></div></div>';
        
        try {
            const data = await api.getContactBook();
            
            if (ownerEmailEl && data.owner) {
                ownerEmailEl.textContent = data.owner;
            }
            
            if (!data.interactions || data.interactions.length === 0) {
                this.contactBookData = [];
                container.innerHTML = '<div class="text-center text-muted py-4">No interactions found.</div>';
                document.getElementById('contact-book-pagination').innerHTML = '';
                return;
            }
            
            this.contactBookData = data.interactions;
            this.currentContactBookPage = 1;
            this.renderContactBookPage();
            
        } catch(e) {
            container.innerHTML = `<div class="text-center text-danger py-4">Error loading data: ${this.escapeHtml(e.message)}</div>`;
            document.getElementById('contact-book-pagination').innerHTML = '';
        }
    },
    filterContactBook() {
        this.currentContactBookPage = 1;
        this.renderContactBookPage();
    },

    getFilteredContactBookData() {
        let data = this.contactBookData || [];
        const filterFrom = (document.getElementById('contact-book-filter-from')?.value || '').toLowerCase();
        const filterTo = (document.getElementById('contact-book-filter-to')?.value || '').toLowerCase();
        
        if (filterFrom || filterTo) {
            data = data.filter(item => {
                const fromMatch = !filterFrom || (item.from && item.from.toLowerCase().includes(filterFrom));
                const toMatch = !filterTo || (item.to && item.to.toLowerCase().includes(filterTo));
                return fromMatch && toMatch;
            });
        }
        return data;
    },

    changeContactBookPage(newPage) {
        const data = this.getFilteredContactBookData();
        if (data.length === 0) return;
        const totalPages = Math.ceil(data.length / 25);
        if (newPage < 1 || newPage > totalPages) return;
        this.currentContactBookPage = newPage;
        this.renderContactBookPage();
    },

    renderContactBookPage() {
        const container = document.getElementById('contact-book-list-container');
        const paginationContainer = document.getElementById('contact-book-pagination');
        if(!container || !paginationContainer) return;
        
        container.innerHTML = '';
        
        const data = this.getFilteredContactBookData();
        const pageSize = 25; // Matching directory page size
        const totalPages = Math.ceil(data.length / pageSize);
        const startIndex = (this.currentContactBookPage - 1) * pageSize;
        const endIndex = Math.min(startIndex + pageSize, data.length);
        const pageData = data.slice(startIndex, endIndex);
        
        this.currentContactBookRowData = {};
        
        let html = `
            <div class="card bg-dark border-secondary shadow-sm m-4">
                <div class="card-body p-3">
                    <h5 class="card-title text-white mb-3">Contact Book by Emails</h5>
                    <div class="list-group" id="contactBookList">
        `;
        
        if (data.length === 0) {
            html += '<div class="text-center py-5 text-muted">No contact interactions found.</div>';
        }
        
        pageData.forEach((item, index) => {
            // Use the same regex parsing from the email body as the directory view
            const parsedContacts = this.parseContactsFromItem({
                mail_bodies: item.mail_bodies,
                name: item.name,
                from_header: item.from
            });
            
            this.currentContactBookRowData[index] = { fromHeader: item.from, toHeader: item.to, contacts: parsedContacts };
            
            let contactsTableHtml = '';
            if (parsedContacts.length > 0) {
                contactsTableHtml = `
                    <div class="table-responsive m-0">
                        <table class="table table-dark table-hover table-striped mb-0" style="font-size: 0.95rem;">
                            <thead class="table-active">
                                <tr>
                                    <th>Full Name</th>
                                    <th>Phone Number</th>
                                    <th>
                                        <div class="d-flex justify-content-between align-items-center">
                                            <span>Email</span>
                                            <button class="btn btn-sm btn-outline-success py-0 px-2" onclick="event.preventDefault(); event.stopPropagation(); ui.exportContactBookContacts('${index}')" title="Export these contacts to CSV">
                                                <i class="bi bi-download me-1"></i> Export
                                            </button>
                                        </div>
                                    </th>
                                </tr>
                            </thead>
                            <tbody>
                `;
                parsedContacts.forEach(contact => {
                    const nameStr = contact.name ? this.escapeHtml(contact.name) : '';
                    const phoneStr = contact.phone ? `<a href="tel:${contact.phone}" class="text-success text-decoration-none fw-bold">${this.escapeHtml(contact.phone)}</a>` : '';
                    const emailStr = contact.email ? `<a href="mailto:${contact.email}" class="text-info text-decoration-none">${this.escapeHtml(contact.email)}</a>` : '';
                    
                    contactsTableHtml += `
                        <tr>
                            <td class="fw-medium text-white">${nameStr}</td>
                            <td>${phoneStr}</td>
                            <td>${emailStr}</td>
                        </tr>
                    `;
                });
                contactsTableHtml += `
                            </tbody>
                        </table>
                    </div>
                `;
            } else {
                contactsTableHtml = `
                    <div class="p-4 text-center text-muted d-flex flex-column align-items-center justify-content-center">
                        <i class="bi bi-person-x display-6 mb-2 text-secondary"></i>
                        <h6 class="text-white mt-2">No Contacts Found</h6>
                        <small>No valid contact information could be extracted from these emails.</small>
                    </div>
                `;
            }
            
            html += `
                <a data-bs-toggle="collapse" href="#collapse-cb-${index}" class="list-group-item list-group-item-action bg-dark text-light border-secondary py-3 mb-2 rounded-3 shadow-sm" style="border-radius: 0.5rem !important; cursor: pointer;">
                    <div class="d-flex w-100 justify-content-between align-items-center">
                        <div>
                            <span class="me-3 text-info small"><i class="bi bi-person-badge me-1"></i> From: ${this.escapeHtml(item.from)}</span>
                            <span class="fw-bold text-white d-block mt-2" style="font-size: 1.1rem;">To: ${this.escapeHtml(item.to)}</span>
                        </div>
                        <span class="badge bg-primary rounded-pill px-3 py-2 ms-3 shadow-sm"><i class="bi bi-people-fill me-1"></i> ${parsedContacts.length} Contacts <i class="bi bi-chevron-down ms-1"></i></span>
                    </div>
                </a>
                <div class="collapse mb-3" id="collapse-cb-${index}">
                    <div class="card card-body bg-dark border-secondary shadow-sm p-0 overflow-hidden">
                        ${contactsTableHtml}
                    </div>
                </div>
            `;
        });
        
        html += `
                    </div>
                </div>
            </div>
        `;
        
        container.innerHTML = html;
        
        // Render pagination controls
        let paginationHtml = '';
        if (totalPages > 1) {
            paginationHtml = `
                <small class="text-muted ms-2">Showing <strong class="text-dark">${startIndex + 1}</strong> to <strong class="text-dark">${endIndex}</strong> of <strong class="text-dark">${data.length}</strong> entries</small>
                <nav>
                    <ul class="pagination pagination-sm mb-0 me-2">
                        <li class="page-item ${this.currentContactBookPage === 1 ? 'disabled' : ''}">
                            <a class="page-link cursor-pointer" onclick="ui.changeContactBookPage(${this.currentContactBookPage - 1})">Previous</a>
                        </li>
            `;
            
            let startPage = Math.max(1, this.currentContactBookPage - 2);
            let endPage = Math.min(totalPages, startPage + 4);
            if (endPage - startPage < 4) {
                startPage = Math.max(1, endPage - 4);
            }
            
            for (let i = startPage; i <= endPage; i++) {
                paginationHtml += `
                    <li class="page-item ${this.currentContactBookPage === i ? 'active' : ''}">
                        <a class="page-link cursor-pointer" onclick="ui.changeContactBookPage(${i})">${i}</a>
                    </li>
                `;
            }
            
            paginationHtml += `
                        <li class="page-item ${this.currentContactBookPage === totalPages ? 'disabled' : ''}">
                            <a class="page-link cursor-pointer" onclick="ui.changeContactBookPage(${this.currentContactBookPage + 1})">Next</a>
                        </li>
                    </ul>
                </nav>
            `;
            paginationContainer.innerHTML = paginationHtml;
        } else {
            paginationContainer.innerHTML = `<small class="text-muted ms-2">Showing ${data.length} entries</small>`;
        }
    },

    escapeHtml(unsafe) {
        return (unsafe || '').toString()
             .replace(/&/g, "&amp;")
             .replace(/</g, "&lt;")
             .replace(/>/g, "&gt;")
             .replace(/"/g, "&quot;")
             .replace(/'/g, "&#039;");
    },

    exportContactBookContacts(indexStr) {
        const index = parseInt(indexStr);
        const data = this.currentContactBookRowData[index];
        if (!data || !data.contacts || data.contacts.length === 0) {
            alert("No contacts to export.");
            return;
        }

        // Clean sender/receiver names for filename
        const cleanFrom = (data.fromHeader || 'sender').split('@')[0].replace(/[^a-z0-9]/gi, '_').toLowerCase();
        const filename = `contact_book_${cleanFrom}_interaction.csv`;

        const headers = ['Full Name', 'Phone Number', 'Email'];
        const csvRows = [headers.map(h => `"${h}"`).join(',')];

        data.contacts.forEach(contact => {
            const row = [
                contact.name || '',
                contact.phone || '',
                contact.email || ''
            ];
            const escapedRow = row.map((val, idx) => {
                let strVal = String(val).replace(/"/g, '""');
                if (idx === 1 && strVal) strVal = "	" + strVal;
                return `"${strVal}"`;
            });
            csvRows.push(escapedRow.join(','));
        });

        const csvString = csvRows.join('\n');
        const blob = new Blob([csvString], { type: 'text/csv;charset=utf-8;' });
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.setAttribute('download', filename);
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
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

window.ui = ui;
