<script>
(function(){
  'use strict';

  // ============================================================
  // EDGE-INJECT OVERRIDES — zero rebuild, works on every page
  // Priority: bySlug > byLocality > byService > defaults
  // ============================================================
  var EDGE_CONFIG = {
    global: {
      wa: "919876543210",
      phone: "919876543210",
      coupon: "VIP500IVF"
    },
    bySlug: {
      // Example override — replace with your top-rented slugs:
      // "ivf-treatment-in-jaydev-vihar-751024": {
      //   wa: "919999999999", phone: "919999999999",
      //   sponsorName: "Dr. Sharma IVF Centre",
      //   sponsorHeadline: "⚠️ ONLY 1 SPOT LEFT — Jaydev Vihar IVF",
      //   sponsorCta: "Claim Free AMH Report"
      // }
    },
    byLocality: {
      // "patia": { wa: "919888888888", phone: "919888888888" },
      // "chandrasekharpur": { wa: "919777777777" }
    },
    byService: {
      // "ivf": { wa: "919666666666" },
      // "iui": { wa: "919666666666" }
    }
  };

  function getBodyAttr(name){
    return document.body ? document.body.getAttribute(name) : null;
  }

  function resolveEdgeConfig(){
    var slug = getBodyAttr('data-slug') || '';
    var loc = (getBodyAttr('data-locality') || '').toLowerCase().replace(/\s+/g, '-');
    var svc = (getBodyAttr('data-service') || '').toLowerCase().replace(/[^a-z0-9]+/g, '-');

    var resolved = {
      wa: EDGE_CONFIG.global.wa,
      phone: EDGE_CONFIG.global.phone,
      coupon: EDGE_CONFIG.global.coupon,
      sponsorName: null,
      sponsorHeadline: null,
      sponsorCta: null
    };

    function merge(obj){
      if(!obj) return;
      for(var k in obj){
        if(obj[k] !== undefined && obj[k] !== null){
          resolved[k] = obj[k];
        }
      }
    }

    // Priority order: service (lowest), locality, then slug (highest)
    if(EDGE_CONFIG.byService[svc]) merge(EDGE_CONFIG.byService[svc]);
    if(EDGE_CONFIG.byLocality[loc]) merge(EDGE_CONFIG.byLocality[loc]);
    if(EDGE_CONFIG.bySlug[slug]) merge(EDGE_CONFIG.bySlug[slug]);

    return resolved;
  }

  var CFG = resolveEdgeConfig();

  // Expose global state
  window.EMPIRE_ACTIVE_WA = CFG.wa;
  window.EMPIRE_ACTIVE_PHONE = CFG.phone;
  window.EMPIRE_COUPON = CFG.coupon;

  // ============================================================
  // PATCH ALL WHATSAPP LINKS ON PAGE
  // ============================================================
  function patchWhatsAppLinks(){
    var links = document.querySelectorAll('a[href*="wa.me/"]');
    links.forEach(function(a){
      try {
        var url = new URL(a.getAttribute('href'));
        var pathParts = url.pathname.replace(/^\//, '').split('/');
        var oldNumber = pathParts[0] || '';
        if(oldNumber && oldNumber !== CFG.wa){
          pathParts[0] = CFG.wa;
          url.pathname = '/' + pathParts.join('/');
          a.setAttribute('href', url.toString());
        }
        // Patch coupon in message text
        var txt = url.searchParams.get('text');
        if(txt && txt.indexOf('VIP500IVF') !== -1 && CFG.coupon !== 'VIP500IVF'){
          url.searchParams.set('text', txt.replace(/VIP500IVF/g, CFG.coupon));
          a.setAttribute('href', url.toString());
        }
      } catch(e){}
    });
  }

  // ============================================================
  // PATCH tel: LINKS
  // ============================================================
  function patchTelLinks(){
    document.querySelectorAll('a[href^="tel:"]').forEach(function(a){
      a.setAttribute('href', 'tel:+' + CFG.phone);
    });
  }

  // ============================================================
  // OVERRIDE SPONSOR SLOT (if override configured)
  // ============================================================
  function patchSponsorSlot(){
    if(!CFG.sponsorHeadline && !CFG.sponsorName && !CFG.sponsorCta) return;
    var slot = document.getElementById('empire-sponsor-slot');
    if(!slot) return;
    var loc = getBodyAttr('data-locality') || 'Bhubaneswar';
    var svc = getBodyAttr('data-service') || 'IVF';
    var headline = CFG.sponsorHeadline || ('⚠️ ONLY 1 EXCLUSIVE SPOT LEFT FOR ' + loc.toUpperCase() + ' — ' + svc);
    var name = CFG.sponsorName || 'Verified Partner Clinic';
    var cta = CFG.sponsorCta || 'Claim My Free Cost Sheet on WhatsApp';
    var proof = slot.querySelector('.proof');
    var proofHtml = proof ? proof.outerHTML : '';
    var msg = encodeURIComponent('Hi, I want the exclusive ' + svc + ' slot in ' + loc + '. Coupon: ' + CFG.coupon);
    slot.innerHTML =
      '<div class="fomo">' + headline + '</div>' +
      '<div style="font-weight:800;color:#065f46;font-size:16px;margin:6px 0;">🏥 ' + name + '</div>' +
      proofHtml +
      '<div style="font-size:14px;color:#78350f;margin:8px 0;">✅ NMC-registered doctor audit &nbsp; ✅ NABH-grade lab checklist &nbsp; ✅ Insurance/cashless verification</div>' +
      '<a class="btn btn-wa btn-block" target="_blank" rel="noopener" href="https://wa.me/' + CFG.wa + '?text=' + msg + '">💬 ' + cta + '</a>';
  }

  // ============================================================
  // DAILY SLOT / PATIENT COUNTER RE-SYNC (idempotent)
  // ============================================================
  function reSyncDailyCounters(){
    var D = new Date();
    var iso = D.getFullYear() + '-' + String(D.getMonth()+1).padStart(2,'0') + '-' + String(D.getDate()).padStart(2,'0');
    var slug = getBodyAttr('data-slug') || 'home';
    var loc = getBodyAttr('data-locality') || 'Bhubaneswar';
    function h32(str){var h=2166136261;for(var i=0;i<str.length;i++){h^=str.charCodeAt(i);h=Math.imul(h,16777619);}return h>>>0;}
    var slots = 2 + (h32(slug+'|'+iso) % 3);
    var pats = 7 + (h32(slug+loc+'|'+iso) % 12);
    document.querySelectorAll('.js-daily-slots').forEach(function(el){ el.textContent = slots; });
    document.querySelectorAll('.js-daily-patients').forEach(function(el){ el.textContent = pats; });
  }

  // ============================================================
  // RUN
  // ============================================================
  function run(){
    patchWhatsAppLinks();
    patchTelLinks();
    patchSponsorSlot();
    reSyncDailyCounters();
    // If build-time DAILY_JS already ran, this is harmless; if not, it fills gaps.
    if(typeof window.updateLead !== 'function'){
      window.updateLead = function(budget, slot){
        var svc = getBodyAttr('data-service') || 'IVF';
        var locality = getBodyAttr('data-locality') || 'Bhubaneswar';
        var pin = getBodyAttr('data-pincode') || '';
        var msg = '🔥 NEW PRIORITY IVF PATIENT — ' + svc + ' in ' + locality + ' (PIN ' + pin + ') — Budget: ' + budget + ' — Timeline: ' + slot + ' — Coupon: ' + CFG.coupon + ' — Please share doctor list + cost sheet.';
        window.open('https://wa.me/' + CFG.wa + '?text=' + encodeURIComponent(msg), '_blank');
      };
    }
  }

  if(document.readyState === 'loading'){
    document.addEventListener('DOMContentLoaded', run);
  } else {
    run();
  }

  // Re-run if Netlify or dynamic content re-renders
  setTimeout(run, 1500);
})();
</script>