SAFETY = {"Patronus AI","Galileo","Arize AI","Fiddler AI","HiddenLayer","Protect AI","Lakera",
 "Gray Swan AI","Haize Labs","Virtue AI","Credo AI","Holistic AI","Pattern Labs","Goodfire",
 "Transluce","Timaeus","Conjecture","Aligned AI","Elicit (Ought)","FAR.AI","Epoch AI",
 "AI Futures Project","Palisade Research","SaferAI","MLCommons","Frontier Model Forum",
 "AI Alliance","Japan AI Safety Institute","AI Verify Foundation","Humanloop","Giskard"}
INFRA = {"CoreWeave","Lambda","Crusoe","Nebius","Etched","Tenstorrent","Graphcore","FuriosaAI",
 "Rebellions","d-Matrix","Scaleway","OVHcloud","StackIT","T-Systems","Nscale","Modal Labs",
 "Replicate","Baseten","Fal","Deep Infra","Novita AI","Hyperbolic","Anyscale","Lightning AI",
 "Pinecone","Weaviate","Qdrant","Chroma","Zilliz","Vespa.ai","Elastic","MongoDB","Redis",
 "Appen","Toloka","Invisible Technologies","Mercor","Turing","Labelbox","Surge AI","Scale AI",
 "Snorkel AI","Encord","GitHub","GitLab","Vercel","StackBlitz","Weights and Biases"}
ACADEMIC = {"Swiss AI Initiative","Mila Quebec AI Institute","Vector Institute","MIT CSAIL",
 "IIIT Hyderabad","LLM-jp","National Institute of Informatics","RIKEN","AIST","KAIST","ETRI",
 "Matsuo Lab (University of Tokyo)","Charles University UFAL","University of Oslo LTG",
 "Brno University of Technology","Barcelona Supercomputing Center","TurkuNLP","AI Sweden",
 "National Library of Sweden (KBLab)","National Library of Norway","NTNU NorwAI","TNO","SURF",
 "Alexandra Institute","NASK","SpeakLeash","Fraunhofer IAIS","DFKI","Hessian.AI",
 "Forschungszentrum Julich","HPLT Project","CINECA","Babelscape","Aalto University","CENIA",
 "AI Singapore","TAIDE","Pengcheng Laboratory","BAAI (Beijing Academy of AI)","Amii",
 "Koc University KUIS AI","Masakhane","OpenGPT-X","PLLuM","SEA-LION (AI Singapore)",
 "Prince Sultan University RIOTU Lab","SomosNLP","Proxecto Nos","LazarusNLP","VietAI"}

def org_type(org):
    if org in SAFETY: return "AI safety / evaluation organisation"
    if org in INFRA: return "AI infrastructure / data provider"
    if org in ACADEMIC: return "Academic or national model programme"
    return "AI model producer"
