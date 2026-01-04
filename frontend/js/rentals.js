async function loadRentals() {
    const data = await api("/rentals", "GET", null, true);
    const box = document.getElementById("rentals-list");

    box.innerHTML = data.map(r => `
        <div class="card p-3 mb-3">
            <h5>${r.name}</h5>
            <p>Status: ${r.status}</p>
            ${r.status === "returned" ? `
                <button class="btn btn-warning" onclick="review('${r.id}')">Review</button>
            ` : ""}
        </div>
    `).join("");
}

async function review(id) {
    const rating = prompt("Rate 1–5:");
    const comment = prompt("Write a review:");

    await api("/rentals/review", "POST", {
        rental_id: id,
        rating: parseInt(rating),
        comment
    }, true);

    alert("Thank you for the review!");
}

loadRentals();
