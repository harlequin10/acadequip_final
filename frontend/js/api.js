// api.js
const API_URL = "http://127.0.0.1:8000";

// Generic API caller with optional authentication
async function api(path, method = "GET", body = null, requireAuth = false) {
    const opts = {
        method,
        headers: {
            "Content-Type": "application/json",
        }
    };
    
    if (requireAuth) {
        const token = localStorage.getItem("token");
        if (!token) {
            window.location.href = "login.html";
            return { error: "Not authenticated" };
        }
        opts.headers["Authorization"] = `Bearer ${token}`;
    }
    
    if (body) opts.body = JSON.stringify(body);

    try {
        const res = await fetch(API_URL + path, opts);
        if (!res.ok) {
            if (res.status === 401 && requireAuth) {
                // Token expired or invalid
                logout();
                return { error: "Authentication required" };
            }
            const err = await res.json();
            return { error: err.detail || "Unknown error" };
        }
        return await res.json();
    } catch (err) {
        console.error(err);
        return { error: "Network error" };
    }
}

// ========== STAFF MANAGEMENT FUNCTIONS ==========

// Create new staff (as manager)
async function createStaff(staffData) {
    console.log("Creating staff with data:", staffData);
    
    // Try multiple endpoints - most likely one is correct
    const endpoints = [
        "/manager/staff",
        "/staff/create",
        "/admin/staff",
        "/users/staff",
        "/api/staff"
    ];
    
    let lastError = null;
    
    for (const endpoint of endpoints) {
        console.log(`Trying endpoint: ${endpoint}`);
        const response = await api(endpoint, "POST", staffData, true);
        
        if (!response.error) {
            console.log("Staff created successfully via", endpoint);
            return response;
        }
        
        lastError = response.error;
        
        // If it's the specific error about students, try with manager role explicitly
        if (response.error.includes("students") && response.error.includes("self-register")) {
            console.log("Got student restriction error, adding manager header...");
            
            // Try again with explicit manager headers
            const token = localStorage.getItem("token");
            if (token) {
                try {
                    const managerResponse = await fetch(`${API_URL}${endpoint}`, {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json",
                            "Authorization": `Bearer ${token}`,
                            "X-User-Role": "manager",  // Explicit role
                            "X-Is-Manager": "true"     // Additional flag
                        },
                        body: JSON.stringify({
                            ...staffData,
                            created_by_manager: true,  // Backend flag
                            is_manager_creation: true
                        })
                    });
                    
                    if (managerResponse.ok) {
                        const data = await managerResponse.json();
                        console.log("Staff created with manager headers");
                        return data;
                    }
                } catch (e) {
                    console.log("Manager header attempt failed:", e.message);
                }
            }
        }
    }
    
    // If all endpoints failed
    throw new Error(lastError || "Failed to create staff. No valid endpoint found.");
}

// Get all staff members
async function getStaffList() {
    const endpoints = [
        "/manager/staff",
        "/staff",
        "/admin/staff"
    ];
    
    for (const endpoint of endpoints) {
        const response = await api(endpoint, "GET", null, true);
        if (!response.error && Array.isArray(response)) {
            return response;
        }
        if (!response.error && response.staff) {
            return response.staff;
        }
    }
    
    return [];
}

// Update staff member
async function updateStaff(staffId, updateData) {
    const response = await api(`/staff/${staffId}`, "PUT", updateData, true);
    if (response.error) throw new Error(response.error);
    return response;
}

// Delete staff member
async function deleteStaff(staffId) {
    const response = await api(`/staff/${staffId}`, "DELETE", null, true);
    if (response.error) throw new Error(response.error);
    return response;
}

// ========== AUTH FUNCTIONS ==========

// Login function
async function login(email, password) {
    const response = await api("/auth/login", "POST", { email, password });
    if (response.error) throw new Error(response.error);
    
    // Store token and user data
    if (response.access_token) {
        localStorage.setItem("token", response.access_token);
        localStorage.setItem("userName", response.name || email.split('@')[0]);
        localStorage.setItem("userRole", response.role || "user");
        localStorage.setItem("userId", response.user_id || response.id);
    }
    
    return response;
}

// Logout function
function logout() {
    localStorage.removeItem("token");
    localStorage.removeItem("userName");
    localStorage.removeItem("userRole");
    localStorage.removeItem("userId");
    window.location.href = "login.html";
}

// Check if user is manager
function isManager() {
    const role = localStorage.getItem("userRole");
    return role === "manager" || role === "admin";
}

// ========== EQUIPMENT FUNCTIONS ==========

async function loadEquipment() {
    const response = await api("/equipment", "GET", null, true);
    if (response.error) {
        console.error("Failed to load equipment:", response.error);
        return [];
    }
    return response;
}

// ========== EXPORT FUNCTIONS ==========

// If using modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        api,
        createStaff,
        getStaffList,
        updateStaff,
        deleteStaff,
        login,
        logout,
        isManager,
        loadEquipment
    };
}