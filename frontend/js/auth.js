// auth.js - UPDATED VERSION WITH ACTIVE STATUS CHECK

// Check if user is logged in AND active
function isLoggedIn() {
    const token = localStorage.getItem("token");
    const isActive = localStorage.getItem("userIsActive");
    
    // Check if token exists and user is active
    if (token && isActive === "true") {
        return true;
    }
    
    // If token exists but user is not active, log them out
    if (token && isActive === "false") {
        console.warn("User is logged in but account is inactive. Logging out.");
        logout();
    }
    
    return false;
}

// Check if user is active (for conditional rendering)
function isUserActive() {
    return localStorage.getItem("userIsActive") === "true";
}

// Get user info
function getUserInfo() {
    return {
        token: localStorage.getItem("token"),
        role: localStorage.getItem("role"),
        email: localStorage.getItem("userEmail"),
        name: localStorage.getItem("userName"),
        studentId: localStorage.getItem("studentId"),
        userId: localStorage.getItem("userId"),
        initials: localStorage.getItem("userInitials") || "ME",
        isActive: localStorage.getItem("userIsActive") === "true"
    };
}

// Logout function - UPDATED
function logout() {
    localStorage.removeItem("token");
    localStorage.removeItem("role");
    localStorage.removeItem("userEmail");
    localStorage.removeItem("userName");
    localStorage.removeItem("userInitials");
    localStorage.removeItem("userId");
    localStorage.removeItem("studentId");
    localStorage.removeItem("userIsActive");
    
    // Redirect to login page
    window.location.href = "login.html";
}

// Update navigation based on login status - UPDATED
function updateNavigation() {
    const authSection = document.getElementById("auth-section");
    if (!authSection) return;

    if (isLoggedIn() && isUserActive()) {
        const user = getUserInfo();
        
        authSection.innerHTML = `
            <div class="cart-icon" onclick="window.location.href='cart.html'">
                🛒
            </div>
            <div class="profile-container">
                <div class="profile-icon" id="profileIcon" onclick="toggleProfileDropdown()">
                    <img src="https://cdn-icons-png.flaticon.com/512/2940/2940653.png" alt="Profile">
                </div>
                <div class="profile-dropdown" id="profileDropdown">
                    <a href="profile.html">My Profile</a>
                    <a href="rentals.html">My Rentals</a>
                    <a href="settings.html">Settings</a>
                    <hr class="my-1">
                    <a href="#" onclick="logout()">Logout</a>
                </div>
            </div>
        `;
    } else {
        authSection.innerHTML = `
            <div class="cart-icon" onclick="window.location.href='cart.html'">
                🛒
            </div>
            <div class="auth-buttons">
                <a href="register.html">Sign Up</a>
                <a href="login.html">Login</a>
            </div>
        `;
    }
}

// Add a function to check active status on page load (for protected pages)
function checkActiveStatus() {
    if (!isLoggedIn()) {
        // If not logged in, redirect to login
        window.location.href = "login.html";
        return false;
    }
    
    if (!isUserActive()) {
        // If logged in but not active, show message and redirect
        alert("Your account has been deactivated. Please contact administrator.");
        logout();
        return false;
    }
    
    return true;
}

// Toggle profile dropdown
function toggleProfileDropdown() {
    const dropdown = document.getElementById("profileDropdown");
    if (dropdown) {
        dropdown.classList.toggle("show");
    }
}

// Close dropdown when clicking outside
document.addEventListener("DOMContentLoaded", function() {
    updateNavigation();
    
    // Close dropdown when clicking outside
    document.addEventListener("click", function(event) {
        const dropdown = document.getElementById("profileDropdown");
        const profileIcon = document.getElementById("profileIcon");
        
        if (dropdown && dropdown.classList.contains("show") && 
            !dropdown.contains(event.target) && 
            profileIcon && !profileIcon.contains(event.target)) {
            dropdown.classList.remove("show");
        }
    });
});

// Add authenticated API calls with active status check - UPDATED VERSION
async function apiAuth(path, method = "GET", body = null) {
    const token = localStorage.getItem("token");
    const isActive = localStorage.getItem("userIsActive");
    
    // Check if token exists
    if (!token) {
        window.location.href = "login.html";
        return { error: "Authentication required" };
    }
    
    // Check if user is active
    if (isActive === "false") {
        logout();
        return { error: "Account is deactivated. Please contact administrator." };
    }

    const opts = {
        method,
        headers: {
            "Content-Type": "application/json",
            "Authorization": `Bearer ${token}`
        }
    };
    
    if (body) opts.body = JSON.stringify(body);

    try {
        const res = await fetch("http://127.0.0.1:8000" + path, opts);
        
        if (!res.ok) {
            if (res.status === 401) {
                logout(); // Token expired
                return { error: "Session expired. Please login again." };
            }
            
            if (res.status === 403) {
                return { error: "Access denied. Manager privileges required." };
            }
            
            // Check for inactive user response
            if (res.status === 423) { // 423 Locked is appropriate for inactive accounts
                logout();
                return { error: "Account is deactivated." };
            }
            
            try {
                const err = await res.json();
                return { error: err.detail || `Error ${res.status}` };
            } catch (e) {
                return { error: `Error ${res.status}: ${res.statusText}` };
            }
        }
        
        return await res.json();
    } catch (err) {
        console.error(err);
        return { error: "Network error" };
    }
}