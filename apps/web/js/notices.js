// Fixed disclosures, English with the owner's Arabic wording where he specified it.
export const NOTICES = {
  synthetic: { en: "Demo data is SYNTHETIC (generated), not a real plant. It proves the screens render and the numbers add up, nothing about a real plant.",
               ar: "بيانات العرض التجريبي synthetic (مولّدة) وليست مصنعًا حقيقيًا." },
  downtime: { en: "Line downtime is not supported by the engine and is not offered here.",
              ar: "دعم توقف الخطوط غير موجود." },
  needsAccount: { en: "Needs setup/account, not tested live.",
                  ar: "يتطلب إعدادًا/حسابًا، غير مختبر حيًا." },
  replan: { en: "Replan: production quantities only. On synthetic cases it beat keeping the old plan but only slightly beat naive shifting. No real-plant evidence.",
            ar: "إعادة التخطيط: كميات الإنتاج فقط؛ الدليل اصطناعي فقط." },
  status: { en: "Solver statuses are shown exactly as the solver returned them. The UI never upgrades UNKNOWN, FEASIBLE or a time-limit stop to 'optimal'.",
            ar: "تُعرض حالات الحل كما أرجعها الـsolver دون ترقيتها إلى أمثلية." },
};
