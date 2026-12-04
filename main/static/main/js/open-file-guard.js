/**
 * Предупреждение перед скачиванием (window.openFileGuard).
 * Форматы, которые браузер открывает встроенным просмотрщиком,
 * открываются сразу; остальные — только после подтверждения,
 * чтобы пользователь не удивлялся внезапному скачиванию.
 */
(function (global) {
    'use strict';

    const VIEWABLE_EXTENSIONS = [
        'pdf', 'html','png', 'jpg',
    ];

    function extOf(fileNameOrUrl) {
        const clean = String(fileNameOrUrl || '').split('?')[0].split('#')[0];
        const dot   = clean.lastIndexOf('.');
        const slash = Math.max(clean.lastIndexOf('/'), clean.lastIndexOf('\\'));
        if (dot < 0 || dot < slash) return '';
        return clean.slice(dot + 1).toLowerCase();
    }

    function baseName(fileNameOrUrl) {
        const clean = String(fileNameOrUrl || '');
        const slash = Math.max(clean.lastIndexOf('/'), clean.lastIndexOf('\\'));
        return slash >= 0 ? clean.slice(slash + 1) : clean;
    }

    /**
     * Открыть файл: viewable-форматы — сразу, остальные — с подтверждением.
     * @param {string} url       ссылка скачивания
     * @param {string} fileName  исходный путь/имя файла (по нему определяется тип)
     * @returns {Promise<boolean>} true — файл открыт/скачивание начато
     */
    async function open(url, fileName) {
        if (VIEWABLE_EXTENSIONS.includes(extOf(fileName))) {
            global.open(url, '_blank', 'noopener');
            return true;
        }
        const name = baseName(fileName) || 'файл';
        const ok = await global.createModal.confirm(
            `Файл «${name}» нельзя открыть в браузере, скачать?`,
            'Внимание',
            'Скачать',
            'Отмена'
        );
        if (!ok) return false;
        global.open(url, '_blank', 'noopener');
        return true;
    }

    global.openFileGuard = { open, extOf, VIEWABLE_EXTENSIONS };
})(window);
