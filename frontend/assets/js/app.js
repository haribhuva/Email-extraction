// ==========================================================================
// MailLens Core App Logic & Routing
// ==========================================================================

const app = {
    init() {
        // Initialize sub-modules
        ui.init();
        auth.init(); // This will trigger checkAuth and route accordingly

        // Setup Sidebar Navigation
        this.setupNavigation();
    },

    setupNavigation() {
        const navLinks = document.querySelectorAll('.nav-menu-link');
        
        navLinks.forEach(link => {
            link.addEventListener('click', (e) => {
                e.preventDefault();
                
                // Remove active class from all
                navLinks.forEach(l => l.classList.remove('active'));
                
                // Add active to clicked
                link.classList.add('active');
                
                const targetSection = link.getAttribute('data-target');
                if(targetSection) {
                    this.loadSection(targetSection);
                }
            });
        });
    },

    switchView(viewId) {
        // Switch between the main full-page views: 'login-view' or 'dashboard-view'
        document.querySelectorAll('.view-section').forEach(v => {
            v.classList.add('d-none');
            v.classList.remove('active', 'fade-in');
        });
        
        const target = document.getElementById(viewId);
        if(target) {
            target.classList.remove('d-none');
            target.classList.add('active', 'fade-in');
        }
    },

    loadSection(sectionId) {
        // Switch content within the Dashboard
        document.querySelectorAll('.app-section').forEach(sec => {
            sec.classList.add('d-none');
            sec.classList.remove('fade-in');
        });
        
        const target = document.getElementById(sectionId);
        if(target) {
            target.classList.remove('d-none');
            target.classList.add('fade-in');
            
            // Execute specific logic when a section loads
            if(sectionId === 'emails-section') {
                ui.loadEmails();
            } else if(sectionId === 'overview-section') {
                ui.loadOverview();
            } else if(sectionId === 'directory-section') {
                ui.loadDirectory();
            } else if(sectionId === 'contact-book-section') {
                ui.loadContactBook();
            }
        }
    }
};

// Boot up the application when the DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    app.init();
});
