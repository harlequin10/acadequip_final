// studentprofile.js - UPDATED FOR YOUR API STRUCTURE

// Load all students
async function loadStudentProfiles() {
    try {
        console.log('Loading student profiles...');
        
        // Check if user is a manager
        const userRole = localStorage.getItem("role");
        if (userRole !== 'manager') {
            alert('Access denied. Manager privileges required.');
            window.location.href = "dashboard.html";
            return;
        }
        
        // Use your api function with authentication
        const res = await api("/users/", "GET", null, true);
        
        if (res && res.error) {
            console.error('Error from API:', res.error);
            alert(`Error: ${res.error}`);
            return;
        }

        if (!Array.isArray(res)) {
            console.error('Expected array but got:', res);
            alert('Invalid response from server');
            return;
        }

        console.log(`Fetched ${res.length} users`);
        const students = res.filter(u => u.role === "student");
        console.log(`Found ${students.length} students`);
        
        // Update total students count
        const totalStudentsElement = document.getElementById("totalStudents");
        if (totalStudentsElement) {
            totalStudentsElement.textContent = students.length;
        }

        const studentCardsDiv = document.getElementById("studentCards");
        if (!studentCardsDiv) {
            console.error('studentCards element not found');
            return;
        }

        // If no students found
        if (students.length === 0) {
            studentCardsDiv.innerHTML = `
                <div class="no-students">
                    <p>No students found in the system.</p>
                    <p>Students can register at the registration page.</p>
                </div>
            `;
            return;
        }

        // Render student cards
        studentCardsDiv.innerHTML = students.map(u => {
            const isApproved = u.is_active;
            const createdAt = u.created_at ? 
                `Created: ${new Date(u.created_at).toLocaleString()}` : 
                '';
                
            return `
            <div class="student-card">
                <h3>${u.first_name} ${u.middle_name || ""} ${u.last_name}</h3>
                <p><strong>Email:</strong> ${u.email}</p>
                <p><strong>Student ID:</strong> ${u.student_id || "-"}</p>
                <p><strong>Role:</strong> ${u.role}</p>
                ${isApproved ? 
                    `<p class="status-active"><strong>Status:</strong> Active</p>` : 
                    `<p class="status-pending"><strong>Status:</strong> Pending Approval</p>`
                }
                ${createdAt ? `<p><small>${createdAt}</small></p>` : ''}
                <div class="btn-group">
                    ${isApproved
                        ? `<button class="edit-btn" onclick="editStudent('${u.id}')">Edit</button>
                           <button class="delete-btn" onclick="deleteStudent('${u.id}')">Delete</button>`
                        : `<button class="approve-btn" onclick="approveStudent('${u.id}')">Approve</button>
                           <button class="reject-btn" onclick="rejectStudent('${u.id}')">Reject</button>`
                    }
                </div>
            </div>`;
        }).join("");
        
    } catch (error) {
        console.error('Error loading student profiles:', error);
        alert('Failed to load student profiles. Check console for details.');
    }
}

// Approve student
async function approveStudent(id) {
    if (!confirm("Approve this student? They will be able to login and use the system.")) return;
    
    try {
        const res = await api(`/users/${id}`, "PATCH", { is_active: true }, true);
        if (res && !res.error) {
            alert("Student approved successfully!");
            await loadStudentProfiles();
        } else {
            alert(res.error || "Failed to approve student");
        }
    } catch (error) {
        console.error('Error approving student:', error);
        alert('Failed to approve student');
    }
}

// Reject student (delete)
async function rejectStudent(id) {
    if (!confirm("Reject this student? This will delete their account permanently.")) return;
    
    try {
        const res = await api(`/users/${id}`, "DELETE", null, true);
        if (res && !res.error) {
            alert("Student rejected and deleted!");
            await loadStudentProfiles();
        } else {
            alert(res.error || "Failed to reject student");
        }
    } catch (error) {
        console.error('Error rejecting student:', error);
        alert('Failed to reject student');
    }
}

// Delete approved student
async function deleteStudent(id) {
    if (!confirm("Delete this student? This action cannot be undone.")) return;
    
    try {
        const res = await api(`/users/${id}`, "DELETE", null, true);
        if (res && !res.error) {
            alert("Student deleted successfully!");
            await loadStudentProfiles();
        } else {
            alert(res.error || "Failed to delete student");
        }
    } catch (error) {
        console.error('Error deleting student:', error);
        alert('Failed to delete student');
    }
}

// Edit approved student
async function editStudent(id) {
    alert(`Edit student ${id} - Feature to be implemented`);
    // You'll need to implement a modal or form for editing
}

// Set profile name
function loadProfileName() {
    const profileName = localStorage.getItem("userName") || "MANAGER";
    const profileNameElement = document.getElementById("profileName");
    if (profileNameElement) {
        profileNameElement.textContent = profileName;
    }
}

// Check authentication on page load
function checkAuth() {
    const token = localStorage.getItem("token");
    const userRole = localStorage.getItem("role");
    
    console.log('Auth check - Token exists:', !!token, 'Role:', userRole);
    
    if (!token) {
        console.log('No token, redirecting to login');
        window.location.href = "login.html";
        return false;
    }
    
    // Check if user is a manager
    if (userRole !== 'manager') {
        console.log('Not a manager, redirecting to dashboard');
        alert('Access denied. Manager privileges required.');
        window.location.href = "dashboard.html";
        return false;
    }
    
    return true;
}

// Initialize when page loads
document.addEventListener("DOMContentLoaded", () => {
    console.log('DOM loaded, initializing student profiles...');
    
    // Check authentication first
    if (!checkAuth()) {
        return;
    }
    
    loadProfileName();
    loadStudentProfiles();
    
    // Add refresh button functionality if you have one
    const refreshBtn = document.getElementById('refreshBtn');
    if (refreshBtn) {
        refreshBtn.addEventListener('click', () => {
            loadStudentProfiles();
        });
    }
});