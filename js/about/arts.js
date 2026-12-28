function openModal(card) {
    const img = card.querySelector('.artwork-image');
    const modal = document.getElementById('modal');
    const modalImg = document.getElementById('modalImage');

    modalImg.src = img.getAttribute('data-full') || img.src;
    modalImg.alt = img.alt;
    modal.classList.add('active');
}

function closeModal() {
    const modal = document.getElementById('modal');
    modal.classList.remove('active');
}

document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
        closeModal();
    }
});

document.querySelectorAll('[data-modal-open]').forEach((card) => {
  card.addEventListener('click', () => openModal(card));
});
document.getElementById('modal').addEventListener('click', closeModal);
