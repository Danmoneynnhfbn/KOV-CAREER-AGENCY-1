const MAX_CV_BYTES = 8 * 1024 * 1024;
const DESTINATION = "daniel@kovcareeragency.org";

const htmlEscape = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
}[char]));

const plain = (value, max = 4000) => String(value ?? "").trim().slice(0, max);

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
  const expectations = plain(form.get("expectations_from_kov"), 4000);
  const profileUrl = plain(form.get("professional_profile_url"), 500);
  const professionTitle = plain(form.get("profession_or_target_title"), 200);
  const salaryRange = plain(form.get("expected_salary_range"), 160);
  const careerDirection = plain(form.get("desired_career_direction"), 3000);
  const privacyConsent = plain(form.get("privacy_consent"), 10);

  if (!fullName || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email) || !phone || !country ||
      !professionalStatus || !serviceInterest || !careerGoals || !expectations || privacyConsent !== "yes") {
    return Response.json({ error: "Please complete all required fields and accept the privacy notice." }, { status: 422 });
  }

  if (profileUrl && !/^https?:\/\//i.test(profileUrl)) {
    return Response.json({ error: "Please enter a valid professional profile URL beginning with https:// or http://." }, { status: 422 });
  }

  const cv = form.get("cv_file");
  const hasCv = cv instanceof File && cv.size > 0;
  if (!hasCv && !profileUrl) {
    return Response.json({ error: "Please upload your CV or provide a professional profile link." }, { status: 422 });
  }

  let attachment;
  if (hasCv) {
    const filename = cv.name.replace(/[\\/]/g, "_").slice(0, 180);
    const extension = filename.split(".").pop()?.toLowerCase();
    const allowed = new Set(["pdf", "doc", "docx"]);
    if (!allowed.has(extension) || cv.size > MAX_CV_BYTES) {
      return Response.json({ error: "CV must be a PDF, DOC or DOCX file no larger than 8 MB." }, { status: 413 });
    }
    const bytes = new Uint8Array(await cv.arrayBuffer());
    if (!bytes.length) {
      return Response.json({ error: "The CV file appears to be empty. Please select another file." }, { status: 422 });
    }
    let binary = "";
    for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    attachment = { filename, content: btoa(binary) };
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
    ["Expectations from KOV", expectations],
    ["Professional profile", profileUrl || "Not supplied"],
    ["CV attachment", attachment ? attachment.filename : "Not attached; profile link supplied"],
    ["Profession / current or target title", professionTitle],
    ["Expected salary range and currency", salaryRange],
    ["Desired career direction, roles or industries", careerDirection]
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
    // Do not expose Resend's response or secrets to the visitor.
    return Response.json({ error: "Email delivery failed. Please try again later or email daniel@kovcareeragency.org." }, { status: 502 });
  }

  return Response.json({ status: "received", message: "Your career inquiry has been sent successfully. KOV will review it and respond if there is a suitable next step." }, { status: 200 });
}

export async function onRequest({ request }) {
  if (request.method === "OPTIONS") return new Response(null, { status: 204 });
  return Response.json({ error: "Method not allowed." }, { status: 405, headers: { Allow: "POST" } });
}
