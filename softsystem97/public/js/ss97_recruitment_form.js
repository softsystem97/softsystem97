/* SS97 Job Applicant Web Form: explanatory choices and document safeguards.
 * Server validation remains authoritative. Nothing here certifies identity.
 */
(function () {
  "use strict";
  if (!/^\/ss97-job-apply(?:\/|$)/.test(window.location.pathname)) return;

  var notes = {
    cv_file: "CV : PDF uniquement, 8 Mo maximum. Expérience et parcours professionnel.",
    cover_letter_file: "Lettre de motivation : PDF uniquement, 8 Mo maximum.",
    photo_file: "Photo : JPG ou PNG uniquement, 8 Mo maximum.",
    diploma_file: "Diplôme ou attestation de compétence : PDF, JPG ou PNG, 8 Mo maximum.",
    id_document_file: "Identité : pièce officielle lisible, PDF, JPG ou PNG, 8 Mo maximum. Ne communiquez pas votre pièce dans un message public."
  };
  var tracks = {
    '': 'Choisir votre parcours',
    N2: 'N2 — Informatique généraliste',
    N3: 'N3 — Assistance bancaire',
    N4: 'N4 — Cybersécurité'
  };
  var fileTypes = {
    cv_file: ['pdf'],
    cover_letter_file: ['pdf'],
    photo_file: ['jpg', 'jpeg', 'png'],
    diploma_file: ['pdf', 'jpg', 'jpeg', 'png'],
    id_document_file: ['pdf', 'jpg', 'jpeg', 'png']
  };

  function attachLocalFile(fieldname) {
    var form = window.frappe && window.frappe.web_form;
    var control = form && form.fields_dict && form.fields_dict[fieldname];
    if (!control || typeof control.on_attach_click !== 'function') return false;
    if (control.ss97LocalAttachment) return true;

    var picker = document.createElement('input');
    picker.type = 'file';
    picker.hidden = true;
    var extensions = fileTypes[fieldname];
    picker.accept = extensions.map(function (extension) { return '.' + extension; }).join(',');
    document.body.appendChild(picker);

    picker.addEventListener('change', function () {
      var file = picker.files[0];
      if (!file) return;
      var extension = file.name.split('.').pop().toLowerCase();
      if (!extensions.includes(extension) || /[,/\\]/.test(file.name) || file.name.length > 180 ||
          !file.size || file.size > 8 * 1024 * 1024) {
        window.frappe.msgprint(notes[fieldname]);
        return;
      }
      var reader = new FileReader();
      reader.onload = function () {
        // The Web Form saves embedded files after creating the applicant.
        // The same request validates their contents and stores them privately.
        control.set_value(file.name + ',' + reader.result);
      };
      reader.onerror = function () {
        window.frappe.msgprint('Le fichier ne peut pas être lu. Sélectionnez-le de nouveau.');
      };
      reader.readAsDataURL(file);
    });

    control.on_attach_click = function () {
      picker.value = '';
      picker.click();
    };
    control.ss97LocalAttachment = true;
    return true;
  }

  function addHelp(fieldname, message) {
    var field = document.querySelector('[data-fieldname="' + fieldname + '"]');
    if (!field || field.querySelector('.ss97-field-guidance')) return;
    var help = document.createElement('p');
    help.className = 'ss97-field-guidance';
    help.style.cssText = 'font-size:.85rem;line-height:1.5;color:#45546a;margin:.3rem 0 .6rem';
    help.textContent = message;
    field.appendChild(help);
  }

  function enhance() {
    var select = document.querySelector('select[data-fieldname="technician_type"]');
    if (!select) return false;
    // Older cached forms can contain only the historical choices.
    var existing = new Set(Array.from(select.options, function (option) { return option.value; }));
    Object.keys(tracks).forEach(function (value) {
      if (existing.has(value)) return;
      var option = document.createElement('option');
      option.value = value;
      select.appendChild(option);
    });
    Array.prototype.forEach.call(select.options, function (option) {
      if (Object.prototype.hasOwnProperty.call(tracks, option.value)) {
        option.textContent = tracks[option.value];
      }
    });
    addHelp('technician_type', 'La candidature ne donne pas accès aux interventions avant examen et validation humaine.');
    Object.keys(notes).forEach(function (key) { addHelp(key, notes[key]); });
    addHelp('id_document_file', 'Le contrôle de format ne garantit pas l’authenticité de la pièce : un responsable doit la vérifier avant toute habilitation.');
    return Object.keys(fileTypes).map(attachLocalFile).every(Boolean);
  }

  if (!enhance()) {
    var observer = new MutationObserver(function () {
      if (enhance()) observer.disconnect();
    });
    observer.observe(document.documentElement, {childList: true, subtree: true});
    window.addEventListener('load', enhance, {once: true});
  }
})();
