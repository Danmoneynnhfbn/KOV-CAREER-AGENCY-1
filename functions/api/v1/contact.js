const MAX_CV_BYTES = 8 * 1024 * 1024;
const DESTINATION = "daniel@kovcareeragency.org";

const htmlEscape = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
}[char]));

const plain = (value, max = 4000) => String(value ?? "").trim().slice(0, max);

const fileMatchesExtension = (bytes, extension) => {
  if (extension === "pdf") {
    return bytes.length >= 5 &&
      bytes[0] === 0x25 && bytes[1] === 0x50 && bytes[2] === 0x44 &&
      bytes[3] === 0x46 && bytes[4] === 0x2d;
  }

  if (extension === "doc") {
    const signature = [0xd0, 0xcf, 0x11, 0xe0, 0xa1, 0xb1, 0x1a, 0xe1];
    return signature.every((value, index) => bytes[index] === value);
  }

  if (extension === "docx") {
    return bytes.length >= 4 &&
      bytes[0] === 0x50 && bytes[1] === 0x4b &&
      bytes[2] === 0x03 && bytes[3] === 0x04;
  }

  return false;
};

const CV_CONTENT_TYPES = {
  pdf: "application/pdf",
  doc: "application/msword",
  docx: "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
};

export async function onRequestPost({ request, env }) {
  const origin = request.headers.get("Origin");
  const requestUrl = new URL(request.url);
  if (origin && new URL(origin).host !== requestUrl.host) {
    return Response.json({ error: "Cross-origin submission is not allowed." }, { status: 403 });
  }

  if (!env.RESEND_API_KEY || !env.RESEND_FROM_EMAIL) {
    return Response.json({ error: "Email delivery is not configured yet. Please email daniel@kovcareeragency.org." }, { status: 503 });
  }

  let form;
  try {
    form = await request.formData();
  } catch {
    return Response.json({ error: "Please submit the inquiry form using the website." }, { status: 400 });
  }

  // Honeypot: quiet rejection of automated form submissions.
  if (plain(form.get("website_url"), 200)) {
    return Response.json({ status: "received" }, { status: 200 });
  }

  const fullName = plain(form.get("full_name"), 160);
  const email = plain(form.get("email"), 254).toLowerCase();
  const phone = plain(form.get("phone"), 50);
  const country = plain(form.get("country_of_residence"), 100);
  const professionalStatus = plain(form.get("professional_status"), 120);
  const serviceInterest = plain(form.get("service_interest"), 120);
  const careerGoals = plain(form.get("career_goals"), 4000);
  const privacyConsent = plain(form.get("privacy_consent"), 10);

  if (!fullName || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email) || !phone || !country ||
      !professionalStatus || !serviceInterest || !careerGoals || privacyConsent !== "yes") {
    return Response.json({ error: "Please complete all required fields and accept the privacy notice." }, { status: 422 });
  }

  // This is the public contact form's optional email attachment flow.
  // It is separate from backend_api.py's authenticated candidate-account CV storage endpoint.
  const cv = form.get("cv_file");
  const hasCv = cv instanceof File && cv.size > 0;

  let attachment;
  if (hasCv) {
    const filename = cv.name.replace(/[\\/]/g, "_").slice(0, 180);
    const extension = filename.split(".").pop()?.toLowerCase();

    if (!Object.hasOwn(CV_CONTENT_TYPES, extension)) {
      return Response.json(
        { error: "CV format not supported. Please upload a PDF, DOC or DOCX file." },
        { status: 415 }
      );
    }

    if (cv.size > MAX_CV_BYTES) {
      return Response.json(
        { error: "Your CV is larger than 8 MB. Please upload a smaller PDF, DOC or DOCX file." },
        { status: 413 }
      );
    }

    const bytes = new Uint8Array(await cv.arrayBuffer());
    if (!bytes.length) {
      return Response.json({ error: "The CV file appears to be empty. Please select another file." }, { status: 422 });
    }

    if (!fileMatchesExtension(bytes, extension)) {
      return Response.json(
        { error: "The file contents do not match the selected PDF, DOC or DOCX file type." },
        { status: 415 }
      );
    }

    let binary = "";
    for (let i = 0; i < bytes.length; i += 0x8000) {
      binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    }
    attachment = {
      filename,
      content: btoa(binary),
      content_type: CV_CONTENT_TYPES[extension]
    };
  }

  const serviceLabels = {
    representation: "Private Career Representation",
    resume: "Résumé / CV Writing & Optimization",
    linkedin: "LinkedIn Profile Optimization",
    documents: "Career Documents",
    portfolio: "Career Portfolio Development",
    website: "Personal Career Website",
    positioning: "Professional Career Positioning",
    coaching: "Career Coaching",
    unsure: "Advice choosing a service"
  };
  const fields = [
    ["Full name", fullName],
    ["Professional email", email],
    ["Phone / WhatsApp", phone],
    ["Country of residence", country],
    ["Professional status", professionalStatus],
    ["Service interested in", serviceLabels[serviceInterest] || serviceInterest],
    ["Career goals", careerGoals],
    ["CV attachment", attachment ? attachment.filename : "Not attached"]
  ].filter(([, value]) => value);

  const textBody = fields.map(([label, value]) => label + ":\n" + value).join("\n\n");
  const htmlBody = fields.map(([label, value]) =>
    "<p><strong>" + htmlEscape(label) + ":</strong><br><span style='white-space:pre-wrap'>" + htmlEscape(value) + "</span></p>"
  ).join("");

  const payload = {
    from: env.RESEND_FROM_EMAIL,
    to: [DESTINATION],
    reply_to: email,
    subject: "New KOV Career Inquiry: " + fullName,
    text: textBody,
    html: htmlBody
  };
  if (attachment) payload.attachments = [attachment];

  let resendResponse;
  try {
    resendResponse = await fetch("https://api.resend.com/emails", {
      method: "POST",
      headers: {
        "Authorization": "Bearer " + env.RESEND_API_KEY,
        "Content-Type": "application/json"
      },
      body: JSON.stringify(payload)
    });
  } catch {
    return Response.json({ error: "We could not send your inquiry right now. Please try again or email daniel@kovcareeragency.org." }, { status: 502 });
  }

  if (!resendResponse.ok) {
    // Keep provider details out of the public response while retaining a safe diagnostic.
    console.error("KOV contact email rejected by Resend", { status: resendResponse.status });
    return Response.json({ error: "Email delivery failed. Please try again later or email daniel@kovcareeragency.org." }, { status: 502 });
  }

  return Response.json({ status: "received", message: "Your career inquiry has been sent successfully. KOV will review it and respond if there is a suitable next step." }, { status: 200 });
}

export async function onRequest({ request }) {
  if (request.method === "OPTIONS") return new Response(null, { status: 204 });
  return Response.json({ error: "Method not allowed." }, { status: 405, headers: { Allow: "POST" } });
}
