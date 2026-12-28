frappe.ui.form.on("SS97 Technician Application", {
  refresh(frm) {
    if (frm.is_new() || !frappe.user.has_role("System Manager") ||
        !frm.doc.technician_active || frm.doc.technician_type !== "Standard" ||
        !frm.doc.exam_result) return;
    frm.add_custom_button(__("Créer le profil dirigeant N2"), () => {
      if (frm.is_dirty()) return frappe.msgprint(__("Enregistrez le dossier avant de continuer."));
      frappe.confirm(__("Créer ou retrouver le profil dirigeant N2 de ce dossier ? L’examen sera référencé pour revue. Aucun droit d’intervention ne sera accordé."), () =>
        frappe.call({
          method: "softsystem97.technician_os.director.register",
          type: "POST", freeze: true, args: {application: frm.doc.name},
          callback(r) {
            if (r.message) frappe.set_route("Form", "SS97 Technician Profile", r.message);
          }
        })
      );
    });
  }
});
