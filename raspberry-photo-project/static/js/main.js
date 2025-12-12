// Основной JavaScript файл для фото-галереи

document.addEventListener('DOMContentLoaded', function() {
    console.log('📸 Документ загружен, инициализирую галерею...');

    // Инициализация галереи
    initGallery();

    // Инициализация модального окна
    initModal();
});

// ====================== ГАЛЕРЕЯ ======================

function initGallery() {
    console.log('🖼️ Инициализация галереи...');
    const gallery = document.querySelector('.gallery');
    if (!gallery) {
        console.warn('⚠️ Элемент .gallery не найден на странице');
        return;
    }

    // Добавляем обработчики кликов на карточки
    document.querySelectorAll('.photo-card').forEach(card => {
        card.addEventListener('click', function(e) {
            // Не открываем модальное окно, если кликнули на кнопку действия
            if (e.target.closest('.action-btn')) {
                return;
            }

            const img = this.querySelector('.photo-img');
            if (img) {
                console.log('🔍 Открытие фото:', img.alt);
                openModal(img.src, img.alt);
            }
        });
    });

    // Кнопки действий
    document.querySelectorAll('.action-btn.view').forEach(btn => {
        btn.addEventListener('click', function(e) {
            e.stopPropagation();
            const card = this.closest('.photo-card');
            const img = card.querySelector('.photo-img');
            if (img) {
                openModal(img.src, img.alt);
            }
        });
    });

    // Кнопки удаления
    document.querySelectorAll('.action-btn.delete').forEach(btn => {
        btn.addEventListener('click', function(e) {
            e.stopPropagation();
            const card = this.closest('.photo-card');
            if (!card) return;

            const photoId = card.dataset.id;
            const filename = card.dataset.filename || 'фотография';

            if (confirm(`Удалить фотографию "${filename}"?`)) {
                deletePhoto(photoId, card);
            }
        });
    });
}

// ====================== УДАЛЕНИЕ ФОТО ======================

function deletePhoto(photoId, cardElement) {
    console.log('🗑️ Удаление фото с ID:', photoId);

    // Показываем индикатор загрузки
    const deleteBtn = cardElement.querySelector('.action-btn.delete');
    const originalText = deleteBtn.innerHTML;
    deleteBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Удаление...';
    deleteBtn.disabled = true;

    // Отправляем запрос на сервер
    fetch(`/api/photos/${photoId}`, {
        method: 'DELETE',
        headers: {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }
    })
    .then(response => {
        if (!response.ok) {
            if (response.status === 404) {
                throw new Error('Фото не найдено на сервере');
            }
            throw new Error(`Ошибка сервера: ${response.status}`);
        }
        return response.json();
    })
    .then(data => {
        console.log('✅ Удаление успешно:', data);

        if (data.success) {
            // Анимация удаления карточки
            cardElement.style.transition = 'all 0.3s ease';
            cardElement.style.opacity = '0';
            cardElement.style.transform = 'scale(0.8)';

            setTimeout(() => {
                cardElement.remove();
                showNotification(data.message, 'success');

                // Если галерея пуста, показываем сообщение
                if (document.querySelectorAll('.photo-card').length === 0) {
                    showEmptyGalleryMessage();
                }
            }, 300);
        } else {
            throw new Error(data.error || 'Неизвестная ошибка');
        }
    })
    .catch(error => {
        console.error('❌ Ошибка удаления:', error);
        showNotification(`Ошибка удаления: ${error.message}`, 'error');

        // Восстанавливаем кнопку
        deleteBtn.innerHTML = originalText;
        deleteBtn.disabled = false;
    });
}

function showEmptyGalleryMessage() {
    const gallery = document.querySelector('.gallery');
    if (!gallery) return;

    gallery.innerHTML = `
        <div class="empty-gallery">
            <i class="fas fa-image"></i>
            <h3>Галерея пуста</h3>
            <p>Добавьте фотографии в папку и нажмите "Обновить"</p>
            <button onclick="location.reload()" class="btn" style="margin-top: 20px;">
                <i class="fas fa-sync-alt"></i> Обновить страницу
            </button>
        </div>
    `;
}

// ====================== МОДАЛЬНОЕ ОКНО ======================

function initModal() {
    console.log('🪟 Инициализация модального окна...');

    // Проверяем, нет ли уже модального окна
    if (document.querySelector('.modal')) {
        return;
    }

    const modal = document.createElement('div');
    modal.className = 'modal';
    modal.innerHTML = `
        <span class="modal-close">&times;</span>
        <div class="modal-content-container">
            <img class="modal-content" id="modal-image">
            <div class="modal-info" id="modal-info"></div>
        </div>
    `;
    document.body.appendChild(modal);

    // Закрытие модального окна
    modal.querySelector('.modal-close').addEventListener('click', closeModal);
    modal.addEventListener('click', function(e) {
        if (e.target === modal) closeModal();
    });

    // Закрытие по ESC
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') closeModal();
    });
}

function openModal(src, alt) {
    const modal = document.querySelector('.modal');
    const modalImg = document.getElementById('modal-image');

    if (!modal || !modalImg) {
        console.error('❌ Модальное окно не инициализировано');
        return;
    }

    modalImg.src = src;
    modalImg.alt = alt;
    modal.style.display = 'flex';

    // Блокируем прокрутку страницы
    document.body.style.overflow = 'hidden';

    console.log('🔍 Модальное окно открыто для:', alt);
}

function closeModal() {
    const modal = document.querySelector('.modal');
    if (!modal) return;

    modal.style.display = 'none';
    document.body.style.overflow = 'auto';
    console.log('🪟 Модальное окно закрыто');
}

// ====================== УТИЛИТЫ ======================

function showNotification(message, type = 'info') {
    console.log(`💬 Уведомление [${type}]:`, message);

    // Создаем уведомление
    const notification = document.createElement('div');
    notification.className = 'notification';
    notification.textContent = message;
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        padding: 15px 25px;
        background: ${type === 'success' ? '#4CAF50' : type === 'error' ? '#f44336' : '#2196F3'};
        color: white;
        border-radius: 8px;
        z-index: 10000;
        animation: slideIn 0.3s ease;
        font-family: sans-serif;
        font-size: 14px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.15);
    `;

    document.body.appendChild(notification);

    // Удаляем через 3 секунды
    setTimeout(() => {
        notification.remove();
    }, 3000);
}

// Стили для анимаций
const style = document.createElement('style');
style.textContent = `
    .modal {
        display: none;
        position: fixed;
        z-index: 1000;
        left: 0;
        top: 0;
        width: 100%;
        height: 100%;
        background: rgba(0, 0, 0, 0.9);
        justify-content: center;
        align-items: center;
    }

    .modal-content {
        max-width: 90%;
        max-height: 90%;
        border-radius: 10px;
    }

    .modal-close {
        position: absolute;
        top: 20px;
        right: 30px;
        color: white;
        font-size: 40px;
        cursor: pointer;
        z-index: 1001;
    }

    .fa-spinner {
        animation: spin 1s linear infinite;
    }

    @keyframes spin {
        0% { transform: rotate(0deg); }
        100% { transform: rotate(360deg); }
    }

    @keyframes slideIn {
        from { transform: translateX(100%); opacity: 0; }
        to { transform: translateX(0); opacity: 1; }
    }
`;
document.head.appendChild(style);

// ====================== ПАГИНАЦИЯ ======================

function initPagination() {
    console.log('🔢 Инициализация пагинации...');

    // Обработка ввода номера страницы
    const pageInput = document.querySelector('.page-input');
    if (pageInput) {
        pageInput.addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                const pageNum = parseInt(this.value);
                const maxPage = parseInt(this.max) || 1;

                if (!isNaN(pageNum) && pageNum >= 1 && pageNum <= maxPage) {
                    window.location.href = `/page/${pageNum}`;
                } else {
                    this.value = this.min || 1;
                }
            }
        });

        pageInput.addEventListener('blur', function() {
            const pageNum = parseInt(this.value);
            const maxPage = parseInt(this.max) || 1;

            if (isNaN(pageNum) || pageNum < 1 || pageNum > maxPage) {
                this.value = this.min || 1;
            }
        });
    }

    // Динамическая загрузка страниц (для будущего использования)
    document.querySelectorAll('.page-link:not(.disabled):not(.active):not(.ellipsis)').forEach(link => {
        link.addEventListener('click', function(e) {
            if (this.getAttribute('href') && !this.classList.contains('disabled')) {
                // Можно добавить индикатор загрузки
                const container = document.querySelector('.container');
                if (container) {
                    container.style.opacity = '0.7';
                    container.style.transition = 'opacity 0.3s ease';
                }
            }
        });
    });
}

// Добавить вызов в DOMContentLoaded
document.addEventListener('DOMContentLoaded', function() {
    console.log('📸 Документ загружен, инициализирую галерею...');

    // Инициализация галереи
    initGallery();

    // Инициализация модального окна
    initModal();

    // Инициализация пагинации
    initPagination();  // ← ДОБАВИТЬ ЭТУ СТРОЧКУ
});
console.log('✅ main.js загружен и готов к работе');