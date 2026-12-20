const MAX_CV_BYTES = 8 * 1024 * 1024;
const CONTACT_DESTINATION = "daniel@kovcareeragency.org";

const htmlEscape = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
}[char]));

const plain = (value, max = 4000) => String(value ?? "").trim().slice(0, max);

const CV_CONTENT_TYPES = {
  pdf: "application/pdf",
  doc: "application/msword",
  docx: "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
};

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

const handleCandidateContact = async (request, env) => {
  if (request.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: { Allow: "POST, OPTIONS" } });
  }
  if (request.method !== "POST") {
    return Response.json(
      { error: "Method not allowed." },
      { status: 405, headers: { Allow: "POST, OPTIONS" } }
    );
  }

  const origin = request.headers.get("Origin");
  const requestUrl = new URL(request.url);
  if (origin) {
    let originUrl;
    try {
      originUrl = new URL(origin);
    } catch {
      return Response.json({ error: "Cross-origin submission is not allowed." }, { status: 403 });
    }
    if (originUrl.host !== requestUrl.host) {
      return Response.json({ error: "Cross-origin submission is not allowed." }, { status: 403 });
    }
  }

  if (!env.RESEND_API_KEY || !env.RESEND_FROM_EMAIL) {
    return Response.json(
      { error: "Email delivery is not configured yet. Please email daniel@kovcareeragency.org." },
      { status: 503 }
    );
  }

  let form;
  try {
    form = await request.formData();
  } catch {
    return Response.json(
      { error: "Please submit the inquiry form using the website." },
      { status: 400 }
    );
  }

  // Honeypot: quietly accept automated submissions without emailing them.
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
    return Response.json(
      { error: "Please complete all required fields and accept the privacy notice." },
      { status: 422 }
    );
  }

  // Public contact form CVs are attached to the inquiry email; they are not
  // sent to the separate authenticated candidate-account CV storage endpoint.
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
      return Response.json(
        { error: "The CV file appears to be empty. Please select another file." },
        { status: 422 }
      );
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

  const textBody = fields.map(([label, value]) => label + ":\\n" + value).join("\\n\\n");
  const htmlBody = fields.map(([label, value]) =>
    "<p><strong>" + htmlEscape(label) + ":</strong><br><span style='white-space:pre-wrap'>" + htmlEscape(value) + "</span></p>"
  ).join("");

  const payload = {
    from: env.RESEND_FROM_EMAIL,
    to: [CONTACT_DESTINATION],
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
    return Response.json(
      { error: "We could not send your inquiry right now. Please try again or email daniel@kovcareeragency.org." },
      { status: 502 }
    );
  }

  if (!resendResponse.ok) {
    console.error("KOV contact email rejected by Resend", { status: resendResponse.status });
    return Response.json(
      { error: "Email delivery failed. Please try again later or email daniel@kovcareeragency.org." },
      { status: 502 }
    );
  }

  return Response.json({
    status: "received",
    message: "Your career inquiry has been sent successfully. KOV will review it and respond if there is a suitable next step."
  }, { status: 200 });
};

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    // This project uses Pages Advanced Mode. Its _worker.js is the active
    // router; the /functions directory is ignored by Cloudflare in this mode.
    // Therefore the public contact endpoint must be handled here.
    if (url.pathname === "/api/v1/contact") {
      return handleCandidateContact(request, env);
    }

    if (url.hostname.toLowerCase() === "kovcareeragency.org") {
      url.hostname = "www.kovcareeragency.org";
      return Response.redirect(url.toString(), 308);
    }

    const compressedRoutes = new Map([
      ["/data/kov-discovery-catalog.jsonld", "/data/kov-discovery-catalog.jsonld.gz"],
      ["/data/kov-dataset-catalog.jsonld", "/data/kov-dataset-catalog.jsonld.gz"],
      ["/data/taxonomy/verified-expanded-taxonomy.json", "/data/taxonomy/verified-expanded-taxonomy.json.gz"],
      ["/data/catalogues/audiences.json", "/data/catalogues/audiences.json.gz"],
      ["/data/catalogues/job-titles.json", "/data/catalogues/job-titles.json.gz"],
      ["/data/catalogues/occupations.json", "/data/catalogues/occupations.json.gz"],
      ["/data/catalogues/industries.json", "/data/catalogues/industries.json.gz"],
      ["/data/catalogues/skills.json", "/data/catalogues/skills.json.gz"],
      ["/data/catalogues/qualifications.json", "/data/catalogues/qualifications.json.gz"],
      ["/data/catalogues/professional-terms.json", "/data/catalogues/professional-terms.json.gz"],
      ["/data/catalogues/job-functions.json", "/data/catalogues/job-functions.json.gz"],
      ["/data/catalogues/seniority-levels.json", "/data/catalogues/seniority-levels.json.gz"],
      ["/data/catalogues/employment-types.json", "/data/catalogues/employment-types.json.gz"],
      ["/data/catalogues/career-challenges.json", "/data/catalogues/career-challenges.json.gz"],
      ["/data/catalogues/career-search-intents.json", "/data/catalogues/career-search-intents.json.gz"],
      ["/data/catalogues/faqs.json", "/data/catalogues/faqs.json.gz"],
      ["/data/catalogues/languages.json", "/data/catalogues/languages.json.gz"],
      ["/data/catalogues/countries.json", "/data/catalogues/countries.json.gz"],
      ["/data/catalogues/cities.json", "/data/catalogues/cities.json.gz"],
      ["/data/catalogues/towns-localities.json", "/data/catalogues/towns-localities.json.gz"],
      ["/data/catalogues/institutions.json", "/data/catalogues/institutions.json.gz"],
    ]);

    const compressedPath = compressedRoutes.get(url.pathname);
    if (compressedPath) {
      const assetUrl = new URL(compressedPath, url);
      // Request the backing package without additional negotiation from ASSETS.
      const assetHeaders = new Headers(request.headers);
      assetHeaders.set("Accept-Encoding", "identity");
      const assetRequest = new Request(assetUrl, {
        method: request.method,
        headers: assetHeaders,
      });
      const asset = await env.ASSETS.fetch(assetRequest);
      if (!asset.ok) return asset;

      const headers = new Headers(asset.headers);
      const assetEncoding = (headers.get("Content-Encoding") || "").trim().toLowerCase();
      const contentType = url.pathname.endsWith(".jsonld")
        ? "application/ld+json; charset=utf-8"
        : "application/json; charset=utf-8";
      headers.set("Content-Type", contentType);
      headers.set("Cache-Control", "public, max-age=3600");
      const vary = new Set((headers.get("Vary") || "").split(",").map((value) => value.trim()).filter(Boolean));
      vary.add("Accept-Encoding");
      headers.set("Vary", [...vary].join(", "));
      headers.delete("Content-Length");
      headers.delete("Content-Encoding");

      // Normalize any encoding applied by ASSETS, then decompress the stored
      // .gz package. Return JSON and let the Pages edge negotiate HTTP encoding.
      let packageBody = request.method === "HEAD" ? null : asset.body;
      if (packageBody && assetEncoding === "gzip") {
        packageBody = packageBody.pipeThrough(new DecompressionStream("gzip"));
      } else if (assetEncoding && assetEncoding !== "identity") {
        return new Response("Unsupported catalogue asset encoding", {
          status: 502,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        });
      }
      const decodedBody = packageBody
        ? packageBody.pipeThrough(new DecompressionStream("gzip"))
        : null;
      return new Response(decodedBody, {
        status: asset.status,
        statusText: asset.statusText,
        headers,
      });
    }

    return env.ASSETS.fetch(request);
  },
};
