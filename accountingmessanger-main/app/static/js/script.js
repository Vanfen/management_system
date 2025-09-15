// Main JavaScript file - jQuery Version
$(document).ready(function() {
    console.log('App is ready!');
    
    // Check if we're on the login or register page
    const isAuthPage = window.location.pathname === '/login' || window.location.pathname === '/register';

    // Initialize authentication flow for protected pages
    if (!isAuthPage) {
        initializeAuthentication();
    } else {
        // Hide loading overlay immediately for auth pages and show interface
        hideLoadingOverlay();
        showMainInterface();
    }
    
    // Initialize authentication with proper sequencing
    async function initializeAuthentication() {
        try {
            // Check if we already have valid tokens
            const accessToken = localStorage.getItem('access_token');
            const refreshToken = localStorage.getItem('refresh_token');
            
            // Only show loading overlay if we need to create a new session
            if (!accessToken || !refreshToken) {
                console.log('No tokens found, showing loading overlay and attempting demo auto-login...');
                showLoadingOverlay();
                await performDemoAutoLogin();
                
                // Wait a bit longer to ensure cookies are properly set
                await new Promise(resolve => setTimeout(resolve, 500));
            } else {
                console.log('Existing tokens found, skipping demo login...');
            }
            
            // Now verify authentication
            await verifyAuthenticationAsync();
            loadUserProfile();
            setupLogoutHandlers();
            
            // Hide loading overlay after successful authentication
            hideLoadingOverlay();
            
        } catch (error) {
            console.error('Error during authentication initialization:', error);
            // Fall back to auth check anyway
            setTimeout(() => {
                checkAuthentication();
                loadUserProfile();
                setupLogoutHandlers();
                hideLoadingOverlay();
                showMainInterface(); // Show interface even if auth fails
            }, 1000);
        }
    }
    
    // Async version of authentication check
    function verifyAuthenticationAsync() {
        return new Promise((resolve, reject) => {
            const accessToken = localStorage.getItem('access_token');
            const refreshToken = localStorage.getItem('refresh_token');
            
            // If no tokens, redirect to login
            if (!accessToken || !refreshToken) {
                console.log('No authentication tokens found, redirecting to login');
                redirectToLogin();
                reject(new Error('No tokens found'));
                return;
            }
            
            // Make a test API call to verify token validity
            $.ajax({
                url: '/api/users/me',
                method: 'GET',
                headers: {
                    'Authorization': `Bearer ${accessToken}`
                },
                timeout: 15000,
                success: function(data) {
                    console.log('Authentication check successful');
                    sessionStorage.setItem('auth_verified', 'true');
                    resolve(data);
                },
                error: function(xhr, status, error) {
                    if (xhr.status === 401) {
                        console.log('Token expired, attempting refresh');
                        // Try refresh and resolve/reject based on that
                        refreshAccessTokenAsync(refreshToken)
                            .then(resolve)
                            .catch(reject);
                    } else {
                        console.log('Authentication failed with status:', xhr.status, error);
                        redirectToLogin();
                        reject(new Error(`Authentication failed: ${error}`));
                    }
                }
            });
        });
    }
    
    // Async version of token refresh
    function refreshAccessTokenAsync(refreshToken) {
        return new Promise((resolve, reject) => {
            console.log('Attempting to refresh access token...');
            $.ajax({
                url: '/api/auth/refresh-token',
                method: 'POST',
                contentType: 'application/json',
                timeout: 10000,
                data: JSON.stringify({
                    refresh_token: refreshToken
                }),
                success: function(data) {
                    console.log('Token refresh successful');
                    localStorage.setItem('access_token', data.access_token);
                    localStorage.setItem('refresh_token', data.refresh_token);
                    
                    // Also set tokens in cookies for backend authentication
                    document.cookie = `access_token=${data.access_token}; path=/; max-age=3600; SameSite=Lax`;
                    document.cookie = `refresh_token=${data.refresh_token}; path=/; max-age=86400; SameSite=Lax`;
                    
                    // Update profile with refreshed user data
                    localStorage.setItem('user_data', JSON.stringify(data.user));
                    
                    // Mark authentication as verified
                    sessionStorage.setItem('auth_verified', 'true');
                    resolve(data);
                },
                error: function(xhr, status, error) {
                    console.error('Token refresh failed:', status, error);
                    redirectToLogin();
                    reject(new Error(`Token refresh failed: ${error}`));
                }
            });
        });
    }
    
    // Perform demo auto-login and return a promise
    function performDemoAutoLogin() {
        return new Promise((resolve, reject) => {
            // Generate or get a persistent uuid for this session
            let demoUserId = localStorage.getItem('demo_user_id');
            if (!demoUserId) {
                demoUserId = self.crypto.randomUUID ? self.crypto.randomUUID() : (Date.now().toString(36) + Math.random().toString(36).substr(2, 9));
                localStorage.setItem('demo_user_id', demoUserId);
            }
            
            $.ajax({
                url: '/api/auth/demo-login',
                method: 'POST',
                contentType: 'application/json',
                data: JSON.stringify({ uuid: demoUserId }),
                timeout: 10000, // 10 second timeout
                success: function(data) {
                    console.log('Demo auto-login successful, storing tokens...');
                    
                    // Store tokens in localStorage
                    localStorage.setItem('access_token', data.access_token);
                    localStorage.setItem('refresh_token', data.refresh_token);
                    localStorage.setItem('user_data', JSON.stringify(data.user));
                    
                    // Also set tokens in cookies for backend authentication
                    document.cookie = `access_token=${data.access_token}; path=/; max-age=3600; SameSite=Lax`;
                    document.cookie = `refresh_token=${data.refresh_token}; path=/; max-age=86400; SameSite=Lax`;
                    
                    console.log('Tokens stored successfully');
                    resolve(data);
                },
                error: function(xhr, status, error) {
                    console.error('Demo auto-login failed:', error);
                    reject(new Error(`Demo auto-login failed: ${error}`));
                }
            });
        });
    }
    
    // Example function
    function showMessage() {
        alert('Welcome to the Accounting App!');
    }
    
    // Check if user is authenticated by making a test API call
    function checkAuthentication() {
        const accessToken = localStorage.getItem('access_token');
        const refreshToken = localStorage.getItem('refresh_token');
        
        // If no tokens, redirect to login
        if (!accessToken || !refreshToken) {
            console.log('No authentication tokens found, redirecting to login');
            redirectToLogin();
            return;
        }
        
        // Make a test API call to verify token validity
        $.ajax({
            url: '/api/users/me',
            method: 'GET',
            headers: {
                'Authorization': `Bearer ${accessToken}`
            },
            timeout: 15000, // Increase timeout for initial auth check
            success: function(data) {
                console.log('Authentication check successful');
                // Mark authentication as complete
                sessionStorage.setItem('auth_verified', 'true');
            },
            error: function(xhr, status, error) {
                // If token is invalid or expired (401), try to refresh it
                if (xhr.status === 401) {
                    console.log('Token expired, attempting refresh');
                    refreshAccessToken(refreshToken);
                } else {
                    // For other errors, redirect to login
                    console.log('Authentication failed with status:', xhr.status, error);
                    redirectToLogin();
                }
            }
        });
    }
    
    // Refresh the access token using the refresh token
    function refreshAccessToken(refreshToken) {
        console.log('Attempting to refresh access token...');
        $.ajax({
            url: '/api/auth/refresh-token',
            method: 'POST',
            contentType: 'application/json',
            timeout: 10000,
            data: JSON.stringify({
                refresh_token: refreshToken
            }),
            success: function(data) {
                console.log('Token refresh successful');
                localStorage.setItem('access_token', data.access_token);
                localStorage.setItem('refresh_token', data.refresh_token);
                
                // Also set tokens in cookies for backend authentication
                document.cookie = `access_token=${data.access_token}; path=/; max-age=3600; SameSite=Lax`;
                document.cookie = `refresh_token=${data.refresh_token}; path=/; max-age=86400; SameSite=Lax`;
                
                // Update profile with refreshed user data
                localStorage.setItem('user_data', JSON.stringify(data.user));
                displayUserProfile(data.user);
                
                // Mark authentication as verified
                sessionStorage.setItem('auth_verified', 'true');
            },
            error: function(xhr, status, error) {
                // If refresh fails, redirect to login
                console.error('Token refresh failed:', status, error);
                redirectToLogin();
            }
        });
    }
    
    // Logout user from the application
    function logoutUser() {
        const refreshToken = localStorage.getItem('refresh_token');
        
        if (refreshToken) {
            // Call the logout API to revoke the token on the server side
            $.ajax({
                url: '/api/auth/logout',
                method: 'POST',
                contentType: 'application/json',
                data: JSON.stringify({
                    refresh_token: refreshToken
                }),
                complete: function() {
                    // Regardless of the server response, clear local storage and redirect
                    redirectToLogin();
                }
            });
        } else {
            redirectToLogin();
        }
    }
    
    // Setup event listeners for logout buttons
    function setupLogoutHandlers() {
        // Main logout button in sidebar
        $('#logout-btn').on('click', function(e) {
            e.preventDefault();
            logoutUser();
        });
        
        // Navbar logout button in dropdown
        $('#navbar-logout').on('click', function(e) {
            e.preventDefault();
            logoutUser();
        });
    }
    
    // Helper function to redirect to login page and clear tokens
    function redirectToLogin() {
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        localStorage.removeItem('user_data');
        
        // Also clear cookies
        document.cookie = 'access_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT; SameSite=Lax';
        document.cookie = 'refresh_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT; SameSite=Lax';
        
        window.location.href = '/login';
    }
    
    // Load user profile from localStorage or API
    function loadUserProfile() {
        // First try to get user data from localStorage
        const userData = localStorage.getItem('user_data');
        
        if (userData) {
            // If we have cached user data, use it
            try {
                const user = JSON.parse(userData);
                displayUserProfile(user);
            } catch (error) {
                console.error('Error parsing user data:', error);
                // If parsing fails, try to fetch it
                fetchUserProfile();
            }
        } else {
            // If no cached data, fetch from API
            fetchUserProfile();
        }
    }
    
    // Fetch user profile from API
    function fetchUserProfile() {
        const accessToken = localStorage.getItem('access_token');
        
        if (!accessToken) {
            return;
        }
        
        $.ajax({
            url: '/api/users/me',
            method: 'GET',
            headers: {
                'Authorization': `Bearer ${accessToken}`
            },
            success: function(userData) {
                // Cache the user data
                localStorage.setItem('user_data', JSON.stringify(userData));
                // Display it
                displayUserProfile(userData);
            },
            error: function(xhr, status, error) {
                if (xhr.status === 401) {
                    // If unauthorized, try to refresh the token
                    const refreshToken = localStorage.getItem('refresh_token');
                    if (refreshToken) {
                        refreshAccessToken(refreshToken);
                    } else {
                        redirectToLogin();
                    }
                } else {
                    console.error('Failed to fetch user profile');
                    redirectToLogin();
                }
            }
        });
    }
    
    // Display user profile in the UI
    function displayUserProfile(user) {
        console.log('Displaying user profile:', user);
        let roleNames = user.roles.map(role => role.name).join(', ');
        console.log('User roles:', roleNames);
        
        // Update profile elements using jQuery
        $('#user-name').text(user.first_name + ' ' + user.last_name);
        $('#user-role').text(roleNames);
        $('#navbar-username').text(user.first_name + ' ' + user.last_name);

        // Show or hide role-specific sections
        console.log('Showing accountant sections...');
        $('#accountant-section').show();
        $('#customers-card').show();
        $('#invoices-card').show();
        
        if (roleNames.includes('admin')) {
            console.log('User is admin, showing admin sections...');
            $('#admin-section').show();
        }
        
        // Show the sidebar and main content now that user is loaded
        showMainInterface();
    }
    
    // Set up global AJAX error handler to catch 401 errors
    function setupAjaxErrorHandler() {
        $(document).ajaxError(function(event, xhr, settings) {
            // If we get a 401 on any request (except auth endpoints)
            if (xhr.status === 401 && 
                !settings.url.includes('/api/auth/login') && 
                !settings.url.includes('/api/auth/refresh-token')) {
                
                // Try to refresh the token
                const refreshToken = localStorage.getItem('refresh_token');
                if (refreshToken) {
                    refreshAccessToken(refreshToken);
                } else {
                    redirectToLogin();
                }
            }
        });
    }
    
    // Initialize the AJAX error handler
    setupAjaxErrorHandler();
    
    // Mobile sidebar functionality
    setupMobileSidebar();
});

// Show loading overlay
function showLoadingOverlay() {
    console.log('Showing loading overlay...');
    const overlay = document.getElementById('auth-loading-overlay');
    if (overlay) {
        overlay.style.display = 'flex';
    }
}

// Hide loading overlay
function hideLoadingOverlay() {
    console.log('Hiding loading overlay...');
    const overlay = document.getElementById('auth-loading-overlay');
    if (overlay) {
        overlay.style.display = 'none';
    }
}

// Show the main interface after authentication
function showMainInterface() {
    console.log('Showing main interface...');
    const sidebar = document.getElementById('sidebar');
    const contentWrapper = document.getElementById('content-wrapper');
    
    if (sidebar) {
        sidebar.style.opacity = '1';
    }
    if (contentWrapper) {
        contentWrapper.style.opacity = '1';
    }
}

// Mobile sidebar functionality
function setupMobileSidebar() {
    // Toggle sidebar on button click
    $('#sidebar-toggle').on('click', function(e) {
        e.preventDefault();
        toggleSidebar();
    });
    
    // Close sidebar when clicking overlay
    $('#sidebar-overlay').on('click', function() {
        closeSidebar();
    });
    
    // Close sidebar when clicking on a nav link (mobile only)
    $('#sidebar .nav-link').on('click', function() {
        if ($(window).width() <= 768) {
            closeSidebar();
        }
    });
    
    // Close sidebar on window resize (if going from mobile to desktop)
    $(window).on('resize', function() {
        if ($(window).width() > 768) {
            closeSidebar();
        }
    });
    
    // Close sidebar when pressing Escape key
    $(document).on('keydown', function(e) {
        if (e.key === 'Escape') {
            closeSidebar();
        }
    });
}

function toggleSidebar() {
    if ($('#sidebar').hasClass('show')) {
        closeSidebar();
    } else {
        openSidebar();
    }
}

function openSidebar() {
    console.log('Opening sidebar');
    $('#sidebar')
        .addClass('show')
        .css('transform', 'translateX(0)');
    
    $('#sidebar-overlay').addClass('show');
    
    // Prevent body scroll when sidebar is open
    $('body').css('overflow', 'hidden');
}

function closeSidebar() {
    console.log('Closing sidebar');
    $('#sidebar')
        .removeClass('show')
        .css('transform', 'translateX(-100%)');
    
    $('#sidebar-overlay').removeClass('show');
    
    // Restore body scroll
    $('body').css('overflow', '');
} 