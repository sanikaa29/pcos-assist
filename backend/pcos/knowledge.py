"""Curated PCOS knowledge base (from the notebook) and the offline hybrid retriever.

The notebook also pulled live PubMed abstracts. This build is offline by design: it uses the curated passages only.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize as l2norm

SEED = 42

SRC = {
    "GL23": ("Teede HJ et al. Recommendations from the 2023 International Evidence-based Guideline for the Assessment and Management of PCOS. Hum Reprod 2023;38(9):1655-1679", "https://doi.org/10.1093/humrep/dead156"),
    "ROTT": ("Rotterdam ESHRE/ASRM PCOS Consensus Workshop Group. Revised 2003 consensus on diagnostic criteria. Fertil Steril 2004;81:19-25", "https://doi.org/10.1016/j.fertnstert.2003.10.004"),
    "AZZ16": ("Azziz R et al. Polycystic ovary syndrome. Nat Rev Dis Primers 2016;2:16057", "https://doi.org/10.1038/nrdp.2016.57"),
    "DK12": ("Diamanti-Kandarakis E, Dunaif A. Insulin resistance and the polycystic ovary syndrome revisited. Endocr Rev 2012;33:981-1030", "https://doi.org/10.1210/er.2011-1034"),
    "MM16": ("McCartney CR, Marshall JC. Polycystic ovary syndrome. N Engl J Med 2016;375:54-64", "https://doi.org/10.1056/NEJMcp1514916"),
    "DEW14": ("Dewailly D et al. The physiology and clinical utility of anti-Mullerian hormone in women. Hum Reprod Update 2014;20:370-385", "https://doi.org/10.1093/humupd/dmt062"),
    "LIM19": ("Lim SS et al. Lifestyle changes in women with polycystic ovary syndrome. Cochrane Database Syst Rev 2019;3:CD007506", "https://doi.org/10.1002/14651858.CD007506.pub4"),
    "DAP20": ("Dapas M et al. Distinct subtypes of PCOS with novel genetic associations: an unsupervised phenotypic clustering analysis. PLoS Med 2020;17:e1003132", "https://doi.org/10.1371/journal.pmed.1003132"),
    "WHO04": ("WHO Expert Consultation. Appropriate body-mass index for Asian populations. Lancet 2004;363:157-163", "https://doi.org/10.1016/S0140-6736(03)15268-3"),
    "WHO08": ("WHO. Waist circumference and waist-hip ratio: report of a WHO expert consultation, 2008", "https://www.who.int/publications/i/item/9789241501491"),
    "AGI25": ("Agirsoy M, Oehlschlaeger MA. A machine learning approach for non-invasive PCOS diagnosis from ultrasound and clinical features. Sci Rep 2025", "https://doi.org/10.1038/s41598-025-10453-9"),
    "HOU26": ("Hou J et al. AutoPCOS: a stepwise multimodal intelligent framework for PCOS risk stratification. Front Endocrinol 2026;17:1760541", "https://doi.org/10.3389/fendo.2026.1760541"),
    "LAK26": ("Lakshmi V, Pushpa B. Explainable multimodal deep learning using cross-attention fusion of ultrasound and clinical features for PCOS. Discover Computing 2026;29:7", "https://doi.org/10.1007/s10791-025-09901-x"),
    "VIV26": ("Vivekanand MSK et al. A fused interpretable architecture for PCOS detection. Procedia Comput Sci 2026;282:369-378", "https://doi.org/10.1016/j.procs.2026.05.084"),
    "KAG": ("Kottarathil P. Polycystic ovary syndrome (PCOS) dataset. Kaggle", "https://www.kaggle.com/datasets/prasoonkottarathil/polycystic-ovary-syndrome-pcos"),
    "NB": ("PCOS-AI methodological note", ""),
}

KB = [
    ("dx1", "diagnosis", "GL23", "2023 diagnostic criteria for adults", "In adults, PCOS is diagnosed with two of three features: clinical or biochemical hyperandrogenism, ovulatory dysfunction, and polycystic ovarian morphology on ultrasound or elevated anti-Mullerian hormone (AMH). Other causes must be excluded. When irregular cycles and hyperandrogenism are both present, ultrasound or AMH is not needed for diagnosis."),
    ("dx2", "ovulatory", "GL23", "Definition of irregular menstrual cycles", "Irregular cycles are defined by time since menarche: within the first year it is normal transition; 1 to 3 years after menarche, cycles under 21 or over 45 days; from 3 years after menarche to perimenopause, cycles under 21 or over 35 days, or fewer than 8 cycles per year; any single cycle over 90 days more than 1 year after menarche. Ovulatory dysfunction can occur even with regular cycles and can be confirmed with serum progesterone."),
    ("dx3", "ovarian", "GL23", "Polycystic ovarian morphology and AMH", "With transvaginal ultrasound using transducers of 8 MHz or more, polycystic ovarian morphology is a follicle number per ovary of 20 or more and/or ovarian volume of 10 mL or more in either ovary. In adults, serum AMH can be used instead of ultrasound to define polycystic ovarian morphology, but neither ultrasound nor AMH is recommended for diagnosis in adolescents within 8 years of menarche."),
    ("dx4", "ovarian", "ROTT", "Rotterdam 2003 ovarian criterion and older thresholds", "The 2003 Rotterdam consensus defined polycystic ovaries as 12 or more follicles of 2-9 mm in each ovary and/or ovarian volume above 10 mL. This lower follicle threshold reflected older ultrasound technology and overcalls polycystic morphology with modern high-resolution probes, especially in young women."),
    ("ph1", "phenotype", "ROTT", "Rotterdam phenotypes A to D", "Combinations of the Rotterdam features give four phenotypes: A (hyperandrogenism, ovulatory dysfunction and polycystic ovaries), B (hyperandrogenism and ovulatory dysfunction), C (hyperandrogenism and polycystic ovaries) and D (ovulatory dysfunction and polycystic ovaries without hyperandrogenism). Phenotypes A and B are the classic forms and carry the greatest metabolic risk, while phenotype D is generally the mildest metabolically."),
    ("ph2", "phenotype", "DAP20", "Data-driven reproductive and metabolic subtypes", "Unsupervised clustering of women with PCOS identified a reproductive subtype, with higher LH and SHBG and lower BMI and insulin, and a metabolic subtype, with higher BMI, glucose and insulin and lower SHBG and LH. The subtypes showed distinct genetic associations, supporting the idea that PCOS has more than one underlying driver."),
    ("ha1", "androgen", "GL23", "Assessing clinical hyperandrogenism", "Clinical hyperandrogenism includes hirsutism, acne and female-pattern hair loss. Hirsutism is assessed with the modified Ferriman-Gallwey score, where a score of 4 to 6 or more indicates hirsutism depending on ethnicity. Self-reported hair growth, acne and hair loss are less specific than a clinician-scored assessment."),
    ("ha2", "androgen", "GL23", "Biochemical hyperandrogenism testing", "Biochemical hyperandrogenism is assessed with total and free testosterone (calculated free testosterone or free androgen index), ideally by liquid chromatography-mass spectrometry. If testosterone is not elevated, androstenedione and DHEA-S may be considered. Hormonal contraception should be stopped for about three months before testing because it suppresses androgen levels."),
    ("ex1", "differential", "GL23", "Conditions to exclude before diagnosing PCOS", "PCOS is a diagnosis of exclusion. Thyroid disease (TSH), hyperprolactinaemia (prolactin) and non-classic congenital adrenal hyperplasia (17-hydroxyprogesterone) should be excluded. Rapid-onset or severe virilisation suggests an androgen-secreting tumour, and Cushing syndrome or hypogonadotropic hypogonadism should be considered when features suggest them."),
    ("ex2", "differential", "AZZ16", "Thyroid and prolactin disorders mimic PCOS", "Hypothyroidism and hyperprolactinaemia can both cause oligomenorrhoea or amenorrhoea and can therefore mimic the ovulatory dysfunction of PCOS. Hypothyroidism can also raise prolactin. Persistently elevated prolactin warrants review of medications and evaluation for a pituitary cause before attributing menstrual irregularity to PCOS."),
    ("ir1", "metabolic", "DK12", "Insulin resistance as a core driver", "Insulin resistance is present in most women with PCOS. It is intrinsic and independent of obesity, though obesity worsens it. Compensatory hyperinsulinaemia acts with LH on ovarian theca cells to increase androgen production and suppresses hepatic sex hormone-binding globulin (SHBG), raising free testosterone. Insulin resistance therefore links the metabolic and reproductive features of PCOS."),
    ("ir2", "metabolic", "GL23", "Metabolic screening in PCOS", "Women with PCOS have a higher risk of impaired glucose tolerance, type 2 diabetes and gestational diabetes. Glycaemic status should be assessed at diagnosis and every one to three years, depending on risk factors. An oral glucose tolerance test is the most accurate test; fasting glucose or HbA1c are alternatives. A lipid profile and blood pressure should also be checked, and weight monitored."),
    ("ir3", "metabolic", "AZZ16", "Acanthosis nigricans and skin darkening", "Acanthosis nigricans, a velvety darkening of the skin typically on the neck, axillae or groin, is a clinical marker of insulin resistance and hyperinsulinaemia. In PCOS it signals a higher metabolic risk and supports metabolic screening."),
    ("ob1", "metabolic", "GL23", "Excess weight and central adiposity", "Excess weight and central adiposity worsen the reproductive, metabolic and psychological features of PCOS. Weight, BMI and waist circumference should be monitored using ethnicity-specific cut-offs, because Asian women develop metabolic risk at a lower BMI."),
    ("ob2", "metabolic", "WHO04", "BMI cut-offs for Asian populations", "A WHO expert consultation found that Asian populations have a higher proportion of body fat and cardiometabolic risk at a lower BMI. It identified a BMI of 23 as the point of increased risk and 27.5 as high risk for public-health action."),
    ("ob3", "metabolic", "WHO08", "Waist-to-hip ratio thresholds", "The WHO expert consultation regards a waist-to-hip ratio of 0.85 or more in women as indicating substantially increased risk of metabolic complications. Central fat distribution is associated with insulin resistance independently of BMI."),
    ("ne1", "neuroendocrine", "MM16", "Neuroendocrine drivers: GnRH, LH and FSH", "In PCOS, a persistently rapid GnRH pulse frequency favours LH over FSH secretion, raising LH and the LH/FSH ratio. LH stimulates theca-cell androgen production, and relative FSH deficiency impairs follicle maturation, which leads to anovulation and an accumulation of small antral follicles. Androgens reduce the sensitivity of the GnRH pulse generator to progesterone feedback, sustaining the cycle."),
    ("ne2", "neuroendocrine", "AZZ16", "LH/FSH ratio is not a diagnostic criterion", "An elevated LH/FSH ratio, often above 2, is common in PCOS, particularly in lean women. It is not universal and varies with the cycle phase, BMI and the assay, so it is not part of the diagnostic criteria. It is best interpreted as evidence of the neuroendocrine component."),
    ("am1", "ovarian", "DEW14", "AMH physiology", "Anti-Mullerian hormone is produced by granulosa cells of preantral and small antral follicles, and serum AMH correlates closely with the antral follicle count. AMH is typically two to three times higher in PCOS and declines with age. Cut-offs depend on the assay, so no universal threshold exists."),
    ("ov1", "ovulatory", "GL23", "Anovulation and endometrial risk", "Chronic anovulation means low luteal progesterone and prolonged unopposed oestrogen exposure of the endometrium. Women with PCOS have a higher risk of endometrial hyperplasia and endometrial cancer. Infrequent menstruation and a thickened endometrium warrant clinical evaluation and discussion of endometrial protection."),
    ("ls1", "lifestyle", "GL23", "Lifestyle as first-line management", "Healthy lifestyle behaviours, covering diet, physical activity and behavioural strategies, are recommended for all women with PCOS to improve general health and prevent weight gain. No specific diet type is better than another; general healthy eating principles apply. Adults should aim for 150 to 300 minutes of moderate or 75 to 150 minutes of vigorous activity per week, plus muscle strengthening on two days, and should limit sedentary time."),
    ("ls2", "lifestyle", "LIM19", "Effect of lifestyle intervention", "Randomised trials summarised by Cochrane show that lifestyle interventions in women with PCOS reduce weight, waist circumference and insulin resistance, and may improve androgen levels. In women with excess weight, a 5 to 10 percent weight loss produces clinically meaningful reproductive and metabolic improvements."),
    ("ls3", "lifestyle", "AGI25", "Diet and lifestyle features in ML models", "In machine-learning studies on the Kaggle PCOS dataset, fast-food consumption and weight gain are among the most influential predictors after follicle counts and AMH. These lifestyle signals likely act through weight gain and insulin resistance, and they are modifiable."),
    ("mg1", "management", "GL23", "Pharmacological options (overview)", "The combined oral contraceptive pill is first-line pharmacological treatment for irregular cycles and hirsutism in adults. Metformin can be added for metabolic features, particularly with a BMI of 25 or more. Anti-obesity medications may be considered alongside lifestyle changes. Letrozole is first-line pharmacological treatment for ovulation induction in infertility. Inositol has limited evidence and is a shared decision. Treatment choice and dosing belong to a clinician."),
    ("mh1", "risk", "GL23", "Psychological health", "PCOS is associated with a higher prevalence of depressive and anxiety symptoms, impaired body image and reduced quality of life. Screening for depression and anxiety is recommended at diagnosis and when clinically indicated."),
    ("rk1", "risk", "AZZ16", "Long-term health risks", "PCOS increases the risk of type 2 diabetes, gestational diabetes and hypertensive disorders of pregnancy, cardiovascular risk factors, obstructive sleep apnoea and endometrial cancer. This is why diagnosis matters even outside a fertility context and why long-term follow-up of metabolic health is advised."),
    ("et1", "etiology", "AZZ16", "Root causes: a multifactorial origin", "PCOS arises from interacting genetic, developmental and environmental factors. Twin and family studies show a substantial heritable component, and genome-wide association studies implicate loci near genes for gonadotropin signalling (LHCGR, FSHR), DENND1A, THADA and the insulin receptor. Animal models suggest that prenatal androgen or AMH exposure can programme PCOS-like traits. Obesity and lifestyle amplify an underlying susceptibility."),
    ("et2", "etiology", "MM16", "Vicious cycle linking the drivers", "The main PCOS mechanisms reinforce one another: hyperinsulinaemia and high LH increase ovarian androgen production; androgens disturb follicle development and GnRH feedback; and anovulation and weight gain worsen insulin resistance. Which mechanism dominates differs between women, which is why identifying the individual drivers guides treatment."),
    ("vd1", "micronutrient", "GL23", "Vitamin D and supplements", "Vitamin D deficiency is frequently reported in PCOS and is associated with insulin resistance in observational studies. Evidence that vitamin or mineral supplementation improves PCOS-specific outcomes is limited or inconsistent, so supplements are not specifically recommended for PCOS beyond correcting a deficiency."),
    ("ml1", "ml_evidence", "AGI25", "XGBoost on clinical and ultrasound features", "Agirsoy and Oehlschlaeger trained XGBoost on the Kaggle PCOS data with feature groups aligned to the Rotterdam criteria. Clinical plus ultrasound features reached an AUC of about 0.985, and adding AMH gave an AUC of about 0.995. The top features were follicle counts on both ovaries, weight gain, AMH, hair growth, menstrual irregularity, fast food, pimples and hair loss. The authors caution that perfect external results need further validation for overfitting or leakage."),
    ("ml2", "ml_evidence", "HOU26", "Stepwise multimodal risk stratification", "AutoPCOS built four models by data availability (clinical only, clinical plus laboratory, clinical plus ultrasound, full) using Random Forest on the Kaggle PCOS data. It reported strong performance in subgroups with BMI under 24 and irregular cycles (precision of 0.929 or more), and added a knowledge base with a large language model to explain risk and personalise recommendations."),
    ("ml3", "ml_evidence", "VIV26", "Explainable fused architecture and a caution on resampling", "Vivekanand et al. combined a clinical model on the 541-record Kaggle dataset with an ultrasound image model, explained with LIME and SHAP, and proposed decision-level fusion. Very high accuracies reported on resampled data should be read with caution: oversampling before the train/test split leaks information and inflates test scores."),
    ("ml4", "ml_evidence", "LAK26", "Cross-attention fusion of ultrasound and clinical data", "Lakshmi and Pushpa fused ResNet50 ultrasound features with a Transformer encoding of 20 selected clinical factors through bidirectional cross-attention, with Grad-CAM++ and attention maps for interpretability. They reported better accuracy, AUC, sensitivity and specificity than unimodal and simple fusion baselines."),
    ("ds1", "dataset", "KAG", "About the Kaggle PCOS dataset", "The dataset holds physical and clinical parameters for 541 women (177 with PCOS) from 10 hospitals in Kerala, India: anthropometrics, vital signs, cycle data, symptoms, lifestyle, hormones (FSH, LH, AMH, TSH, prolactin, progesterone, vitamin D, beta-HCG), random glucose and ultrasound follicle data. It contains no testosterone, so biochemical hyperandrogenism cannot be assessed. Known data issues include numbers stored as text, implausible outliers and an empty trailing column."),
    ("nb1", "ml_evidence", "NB", "Label circularity in PCOS prediction", "Follicle counts and cycle irregularity are components of the diagnostic criteria that define the PCOS label. Models that use them partly re-learn the labelling rule and score very highly. Clinical-only and clinical-plus-laboratory tiers give a fairer estimate of screening value before ultrasound, and SHAP-based root-cause attributions are associations, not causal effects."),
]


def kb_docs() -> list[dict]:
    return [dict(id=i, tag=tag, src=s, title=t, text=x, citation=SRC[s][0], url=SRC[s][1]) for i, tag, s, t, x in KB]


class HybridRetriever:
    """Dense (TF-IDF + SVD, fully offline) plus sparse TF-IDF, merged with reciprocal-rank fusion."""

    def __init__(self, docs: list[dict]):
        self.docs = docs
        texts = [f"{d['title']}. {d['text']}" for d in docs]
        self.sparse = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english").fit(texts)
        self.sparse_m = self.sparse.transform(texts)
        self.dense_tf = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english", min_df=1).fit(texts)
        M = self.dense_tf.transform(texts)
        self.svd = TruncatedSVD(min(128, M.shape[1] - 1, M.shape[0] - 1), random_state=SEED).fit(M)
        self.dense_m = self._dense(texts)

    def _dense(self, texts):
        return l2norm(self.svd.transform(self.dense_tf.transform(texts))).astype("float32")

    def search(self, query: str, k: int = 4, mode: str = "hybrid", pool: int = 20) -> list[dict]:
        pool = min(pool, len(self.docs))
        dense = list(np.argsort(-(self.dense_m @ self._dense([query])[0]))[:pool]) if mode in ("dense", "hybrid") else []
        sparse = list(np.argsort(-(self.sparse_m @ self.sparse.transform([query]).T).toarray().ravel())[:pool]) \
            if mode in ("sparse", "hybrid") else []
        if mode == "dense": order = dense
        elif mode == "sparse": order = sparse
        else:
            rrf = defaultdict(float)
            for lst in (dense, sparse):
                for r, i in enumerate(lst): rrf[i] += 1.0 / (60 + r)
            order = sorted(rrf, key=lambda i: -rrf[i])
        return [self.docs[int(i)] for i in order[:k]]


RET_EVAL = [  # query -> ids of curated passages that answer it (from the notebook)
    ("Why does insulin resistance increase androgen production?", {"ir1", "et2"}), ("Which glucose test should be done in women with PCOS?", {"ir2"}),
    ("dark velvety skin on the neck", {"ir3"}), ("follicle number threshold for polycystic ovaries on ultrasound", {"dx3", "dx4"}),
    ("can AMH replace ultrasound for diagnosis", {"dx3", "am1"}), ("what does a high LH to FSH ratio mean", {"ne1", "ne2"}),
    ("GnRH pulse frequency in PCOS", {"ne1"}), ("how is hirsutism scored", {"ha1"}), ("how to measure testosterone", {"ha2"}),
    ("what counts as an irregular menstrual cycle", {"dx2"}), ("endometrial cancer risk with infrequent periods", {"ov1", "rk1"}),
    ("which conditions must be excluded before diagnosing PCOS", {"ex1", "ex2"}), ("elevated prolactin and missed periods", {"ex2", "ex1"}),
    ("how much exercise is recommended", {"ls1"}), ("does losing weight help PCOS", {"ls2", "ls1"}),
    ("first-line medication for irregular cycles and hirsutism", {"mg1"}), ("is PCOS genetic, what are the root causes", {"et1", "et2"}),
    ("PCOS phenotypes A B C D", {"ph1"}), ("metabolic versus reproductive PCOS subtypes", {"ph2"}), ("BMI cut-off for Asian women", {"ob2"}),
    ("waist to hip ratio risk threshold", {"ob3"}), ("does vitamin D supplementation help", {"vd1"}), ("depression and anxiety in PCOS", {"mh1"}),
    ("why do models with follicle counts score so high", {"nb1", "ml1"})]


def eval_retrieval(ret: HybridRetriever, mode: str, ks=(1, 3, 5)) -> dict:
    hits, rr = {k: [] for k in ks}, []
    for q, rel in RET_EVAL:
        ids = [d["id"] for d in ret.search(q, k=10, mode=mode)]
        for k in ks: hits[k].append(any(i in rel for i in ids[:k]))
        rank = next((r + 1 for r, i in enumerate(ids) if i in rel), None); rr.append(1 / rank if rank else 0)
    return {**{f"hit@{k}": float(np.mean(v)) for k, v in hits.items()}, "MRR": float(np.mean(rr))}
