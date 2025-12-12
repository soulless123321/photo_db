// JavaScript для страницы настроек

document.addEventListener('DOMContentLoaded', function() {
    console.log('⚙️ Страница настроек загружена');

    // Автоматически проверяем текущий путь при загрузке
    const currentPath = document.getElementById('folder-path')?.value;
    if (currentPath) {
        setTimeout(() => checkFolderPath(currentPath), 500);
    }

    // Настраиваем обработчики событий
    setupEventListeners();
});

// ====================== ОБРАБОТЧИКИ СОБЫТИЙ ======================

function setupEventListeners() {
    // Автопроверка пути при вводе
    const pathInput = document.getElementById('folder-path');
    if (pathInput) {
        pathInput.addEventListener('input', function(e) {
            clearTimeout(window.folderCheckTimeout);
            window.folderCheckTimeout = setTimeout(() => {
                checkFolderPath(e.target.value);
            }, 800);
        });
    }

    // Кнопка проверки пути
    const checkBtn = document.getElementById('check-folder-btn');
    if (checkBtn) {
        checkBtn.addEventListener('click', checkCurrentPath);
    }

    // Кнопка изменения папки
    const changeBtn = document.getElementById('change-folder-btn');
    if (changeBtn) {
        changeBtn.addEventListener('click', changeFolder);
    }
}

// ====================== ПРОВЕРКА ПУТИ ======================

function checkFolderPath(path) {
    const resultDiv = document.getElementById('folder-check-result');
    const statusText = document.getElementById('folder-status');
    const changeBtn = document.getElementById('change-folder-btn');
    const checkBtn = document.getElementById('check-folder-btn');

    if (!path.trim()) {
        showCheckResult('Введите путь к папке', 'error');
        if (changeBtn) changeBtn.disabled = true;
        return;
    }

    // Показываем загрузку
    if (checkBtn) {
        checkBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Проверяю...';
        checkBtn.disabled = true;
    }

    fetch('/api/check_folder', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ path: path })
    })
    .then(response => {
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        return response.json();
    })
    .then(data => {
        if (resultDiv && statusText) {
            resultDiv.style.display = 'block';

            if (data.exists && data.is_directory) {
                const imageCount = data.image_count || 0;
                statusText.innerHTML = `
                    <span style="color: #28a745;">
                        <i class="fas fa-check-circle"></i> ✅ Папка найдена!
                        <br>Файлов: ${data.file_count || 0}
                        ${imageCount > 0 ? `<br>Изображений: ${imageCount}` : ''}
                        ${data.file_count === 0 ? '<br><small style="color: #ff9800;">(папка пуста)</small>' : ''}
                    </span>
                `;
                resultDiv.style.background = '#d4edda';
                resultDiv.style.border = '1px solid #c3e6cb';
                if (changeBtn) changeBtn.disabled = false;
            } else {
                let errorMsg = data.error || 'Папка не найдена';
                if (data.exists && !data.is_directory) {
                    errorMsg = 'Это файл, а не папка!';
                }

                statusText.innerHTML = `
                    <span style="color: #dc3545;">
                        <i class="fas fa-times-circle"></i> ❌ ${errorMsg}
                        <br><small>Проверьте правильность пути</small>
                    </span>
                `;
                resultDiv.style.background = '#f8d7da';
                resultDiv.style.border = '1px solid #f5c6cb';
                if (changeBtn) changeBtn.disabled = true;
            }
        }
    })
    .catch(error => {
        if (statusText) {
            statusText.innerHTML = `<span style="color: #dc3545;">
                <i class="fas fa-times-circle"></i> Ошибка проверки: ${error.message}
            </span>`;
        }
        if (resultDiv) {
            resultDiv.style.display = 'block';
            resultDiv.style.background = '#f8d7da';
        }
        if (changeBtn) changeBtn.disabled = true;
    })
    .finally(() => {
        if (checkBtn) {
            checkBtn.innerHTML = '<i class="fas fa-search"></i> Проверить путь';
            checkBtn.disabled = false;
        }
    });
}

// ====================== ИЗМЕНЕНИЕ ПАПКИ ======================

function changeFolder() {
    const pathInput = document.getElementById('folder-path');
    const changeBtn = document.getElementById('change-folder-btn');

    if (!pathInput || !changeBtn) return;

    const path = pathInput.value.trim();

    if (!path) {
        showSettingsAlert('Введите путь к папке', 'error');
        return;
    }

    if (!confirm(`Изменить папку с фото на:\n\n${path}\n\nВсе фото из новой папки будут добавлены в галерею.`)) {
        return;
    }

    changeBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Сохранение...';
    changeBtn.disabled = true;

    fetch('/api/change_folder', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ path: path })
    })
    .then(response => {
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        return response.json();
    })
    .then(data => {
        if (data.success) {
            // Показываем успех
            const resultDiv = document.getElementById('folder-check-result');
            const statusText = document.getElementById('folder-status');

            if (resultDiv && statusText) {
                statusText.innerHTML = `
                    <span style="color: #28a745;">
                        <i class="fas fa-check-circle"></i> ✅ ${data.message}
                    </span>
                `;
                resultDiv.style.background = '#d4edda';
            }

            showSettingsAlert(data.message, 'success');

            // Через 2 секунды переходим на главную
            setTimeout(() => {
                window.location.href = data.redirect || '/';
            }, 2000);
        } else {
            throw new Error(data.error || 'Неизвестная ошибка');
        }
    })
    .catch(error => {
        showSettingsAlert('Ошибка: ' + error.message, 'error');
        if (changeBtn) {
            changeBtn.innerHTML = '<i class="fas fa-save"></i> Сохранить и загрузить фото';
            changeBtn.disabled = false;
        }
    });
}

// ====================== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ======================

function checkCurrentPath() {
    const pathInput = document.getElementById('folder-path');
    if (pathInput) {
        checkFolderPath(pathInput.value);
    }
}

function showCheckResult(message, type) {
    const resultDiv = document.getElementById('folder-check-result');
    const statusText = document.getElementById('folder-status');

    if (!resultDiv || !statusText) return;

    resultDiv.style.display = 'block';
    statusText.innerHTML = message;
    resultDiv.style.background = type === 'error' ? '#f8d7da' : '#d4edda';
    resultDiv.style.border = type === 'error' ? '1px solid #f5c6cb' : '1px solid #c3e6cb';
}

function showSettingsAlert(message, type = 'info') {
    // Создаем временное уведомление
    const alertDiv = document.createElement('div');
    alertDiv.className = `settings-alert settings-alert-${type}`;
    alertDiv.innerHTML = `
        <i class="fas fa-${type === 'success' ? 'check-circle' : type === 'error' ? 'exclamation-triangle' : 'info-circle'}"></i>
        ${message}
    `;

    alertDiv.style.cssText = `
        padding: 15px 20px;
        border-radius: 8px;
        margin-bottom: 20px;
        display: flex;
        align-items: center;
        gap: 12px;
        animation: slideIn 0.3s ease;
        background: ${type === 'success' ? '#d4edda' : type === 'error' ? '#f8d7da' : '#e3f2fd'};
        color: ${type === 'success' ? '#155724' : type === 'error' ? '#721c24' : '#0c5460'};
        border: 1px solid ${type === 'success' ? '#c3e6cb' : type === 'error' ? '#f5c6cb' : '#bee5eb'};
    `;

    const container = document.querySelector('.settings-container');
    if (container) {
        container.insertBefore(alertDiv, container.firstChild);

        // Удаляем через 5 секунд
        setTimeout(() => {
            if (alertDiv.parentNode) {
                alertDiv.remove();
            }
        }, 5000);
    } else {
        // Если контейнера нет, показываем обычный alert
        alert(message);
    }
}

// Добавляем стили для анимаций
const settingsStyles = document.createElement('style');
settingsStyles.textContent = `
    @keyframes slideIn {
        from {
            opacity: 0;
            transform: translateY(-10px);
        }
        to {
            opacity: 1;
            transform: translateY(0);
        }
    }
`;
document.head.appendChild(settingsStyles);

console.log('✅ settings.js загружен и готов к работе');