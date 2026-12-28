frappe.ui.form.on("Issue", {
  refresh(frm) {
    if (frm.is_new() || !["Open", "Replied"].includes(frm.doc.status)) return;
    if (!["N2", "N3", "N4"].some(level =>
      frappe.user_roles.includes("SS97 Technicien " + level))) return;
    frm.add_custom_button(__("Assistance à distance"), () => {
      window.location.assign("/assistance-ticket?ticket=" + encodeURIComponent(frm.doc.name));
    });
  }
});
