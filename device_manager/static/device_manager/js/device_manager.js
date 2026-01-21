// Simple form revert functionality
function revertForm() {
    if (confirm('Вернуть исходные значения?')) {
        // Reload the page without saving
        window.location.reload();
    }
}

// Optional: Add some simple interactivity
document.addEventListener('DOMContentLoaded', function() {
    // Auto-focus first input in form
    const firstInput = document.querySelector('.device-form input');
    if (firstInput) {
        firstInput.focus();
    }

    // Show confirm dialog for delete links
    const deleteLinks = document.querySelectorAll('.btn-delete');
    deleteLinks.forEach(link => {
        link.addEventListener('click', function(e) {
            if (!confirm('Вы уверены, что хотите удалить это устройство?')) {
                e.preventDefault();
            }
        });
    });
});