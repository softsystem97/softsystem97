(function () {
    "use strict";

    const path = window.location.pathname.replace(/\/$/, "");
    if (!/^\/ss97-tech-documents(?:\/|$)/.test(path)) return;

    frappe.ready(function () {
        const method = "softsystem97.recruitment.candidate_upload.";
        const attach = frappe.ui.form.ControlAttach.prototype;
        const originalOptions = attach.set_upload_options;

        attach.set_upload_options = function () {
            originalOptions.call(this);
            if (this.df.fieldname !== "file" ||
                !this.$wrapper.closest('[data-fieldname="documents"][data-fieldtype="Table"]').length) {
                return;
            }

            Object.assign(this.upload_options, {
                method: method + "upload_candidate_document",
                make_attachments_public: false,
                allow_toggle_private: false,
                allow_web_link: false,
                allow_google_drive: false,
                allow_toggle_optimize: false,
                restrictions: {
                    max_file_size: 8 * 1024 * 1024,
                    allowed_file_types: [".pdf", ".jpg", ".jpeg", ".png"],
                },
            });
        };

        if (path === "/ss97-tech-documents" || path === "/ss97-tech-documents/new") {
            frappe.call({method: method + "my_document_form", type: "GET"}).then(function (response) {
                if (response.message) window.location.replace(response.message);
            });
        }
    });
})();
