// Evita envíos dobles: al enviar un formulario, su botón se desactiva
// y muestra "Procesando...". Aplica a todo formulario con la clase "una-vez".
//
// Importante: un botón desactivado no envía su name/value, así que los
// datos de cada formulario deben ir en campos (por ejemplo, <input type="hidden">)
// y no en el botón.
(function () {
    document.addEventListener("submit", function (evento) {
        const form = evento.target;
        if (!form.classList.contains("una-vez")) return;
        if (form.dataset.enviando === "1") {
            evento.preventDefault();
            return;
        }
        form.dataset.enviando = "1";
        form.querySelectorAll('button[type="submit"], button:not([type])').forEach(function (boton) {
            boton.dataset.textoOriginal = boton.innerHTML;
            boton.disabled = true;
            boton.innerHTML = '<span class="spinner-border me-2" aria-hidden="true"></span>Procesando...';
        });
    });

    // Si se vuelve a la página con el botón "atrás", el navegador puede
    // mostrarla tal como quedó: se reactivan los botones.
    window.addEventListener("pageshow", function () {
        document.querySelectorAll("form.una-vez").forEach(function (form) {
            delete form.dataset.enviando;
            form.querySelectorAll("button[data-texto-original]").forEach(function (boton) {
                boton.disabled = false;
                boton.innerHTML = boton.dataset.textoOriginal;
                delete boton.dataset.textoOriginal;
            });
        });
    });
})();
