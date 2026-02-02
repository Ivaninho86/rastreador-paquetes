from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timedelta
import jwt
from passlib.context import CryptContext
from emergentintegrations.llm.chat import LlmChat, UserMessage
import json

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# JWT Configuration
JWT_SECRET = os.environ.get('JWT_SECRET', 'default_secret_key')
JWT_ALGORITHM = os.environ.get('JWT_ALGORITHM', 'HS256')
JWT_EXPIRATION_HOURS = 24 * 7  # 7 days

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# LLM Configuration
EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY')

# Security
security = HTTPBearer()

app = FastAPI(title="UP! Medical Protocols API v2.0 - Global 2026 Edition")
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ========================
# MODELS
# ========================

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    name: str
    language: str = "es"  # es, pt, or en

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: str
    email: str
    name: str
    language: str
    is_premium: bool
    created_at: datetime
    completed_protocols: List[str] = []
    test_scores: Dict[str, int] = {}

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

class ProtocolResponse(BaseModel):
    id: str
    title: str
    title_pt: str
    title_en: str
    description: str
    description_pt: str
    description_en: str
    category: str
    content: str
    content_pt: str
    content_en: str
    is_premium_only: bool
    icon: str
    color: str

class MedicationResponse(BaseModel):
    id: str
    name: str
    category: str
    standard_dose: str
    dilution_es: str
    dilution_en: str
    dilution_pt: str
    route: str
    high_alert: bool
    notes_2026: str

class GasometryInput(BaseModel):
    ph: float
    pco2: float
    hco3: float
    na: float
    cl: float

class GasometryResult(BaseModel):
    anion_gap: float
    anion_gap_interpretation: str
    expected_pco2_min: float
    expected_pco2_max: float
    measured_pco2: float
    winters_interpretation: str
    has_respiratory_acidosis: bool

class QuizGenerateRequest(BaseModel):
    protocol_id: str
    num_questions: int = 5
    language: str = "es"

class QuizGenerateResponse(BaseModel):
    quiz_id: str
    protocol_id: str
    questions: List[Dict[str, Any]]

class QuizAnswer(BaseModel):
    question_id: str
    selected_index: int

class QuizEvaluateRequest(BaseModel):
    quiz_id: str
    answers: List[QuizAnswer]

class QuizEvaluateResponse(BaseModel):
    quiz_id: str
    total_questions: int
    correct_answers: int
    score_percentage: int
    passed: bool
    results: List[Dict[str, Any]]

class SubscriptionUpdate(BaseModel):
    action: str  # "upgrade" or "downgrade"

# ========================
# AUTH HELPERS
# ========================

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(user_id: str) -> str:
    expire = datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS)
    payload = {
        "sub": user_id,
        "exp": expire,
        "iat": datetime.utcnow()
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def decode_access_token(token: str) -> Optional[str]:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload.get("sub")
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    user_id = decode_access_token(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    
    user = await db.users.find_one({"id": user_id})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    
    return user

# ========================
# MEDICATIONS DATABASE
# ========================

MEDICATIONS = [
    # Analgesics
    {"id": "med-001", "name": "Ketorolac", "category": "Analgesic", "standard_dose": "30mg", "dilution_es": "30mg en 10ml SF", "dilution_en": "30mg in 10ml NS", "dilution_pt": "30mg em 10ml SF", "route": "IV/IM", "high_alert": False, "notes_2026": "Max 5 days. Avoid in renal impairment."},
    {"id": "med-002", "name": "Diclofenac", "category": "Analgesic", "standard_dose": "75mg", "dilution_es": "Puro IM", "dilution_en": "Pure IM", "dilution_pt": "Puro IM", "route": "IM", "high_alert": False, "notes_2026": "Deep IM only. Never IV."},
    {"id": "med-003", "name": "Metamizole (Dipyrone)", "category": "Analgesic", "standard_dose": "2g", "dilution_es": "2g en 100ml SF", "dilution_en": "2g in 100ml NS", "dilution_pt": "2g em 100ml SF", "route": "IV", "high_alert": False, "notes_2026": "Risk of agranulocytosis. Monitor for hypotension."},
    {"id": "med-004", "name": "Tramadol", "category": "Analgesic", "standard_dose": "100mg", "dilution_es": "100mg en 100ml SF", "dilution_en": "100mg in 100ml NS", "dilution_pt": "100mg em 100ml SF", "route": "IV", "high_alert": False, "notes_2026": "Slow infusion to avoid seizures."},
    
    # Cardiovascular
    {"id": "med-005", "name": "Adenosine", "category": "Antiarrhythmic", "standard_dose": "6-12mg", "dilution_es": "Puro - Bolo rápido", "dilution_en": "Pure - Rapid bolus", "dilution_pt": "Puro - Bolus rápido", "route": "IV", "high_alert": True, "notes_2026": "Flush immediately with 20ml NS. Warn patient of chest discomfort."},
    {"id": "med-006", "name": "Adrenaline (Epinephrine)", "category": "Vasopressor", "standard_dose": "1mg", "dilution_es": "Puro 1:1000 o 1:10000", "dilution_en": "Pure 1:1000 or 1:10000", "dilution_pt": "Puro 1:1000 ou 1:10000", "route": "IV/IM", "high_alert": True, "notes_2026": "Cardiac arrest: 1mg IV q3-5min. Anaphylaxis: 0.3-0.5mg IM."},
    {"id": "med-007", "name": "Amiodarone", "category": "Antiarrhythmic", "standard_dose": "300mg", "dilution_es": "300mg en 20ml D5W (carga)", "dilution_en": "300mg in 20ml D5W (loading)", "dilution_pt": "300mg em 20ml SG5% (carga)", "route": "IV", "high_alert": True, "notes_2026": "VF/pVT: 300mg bolus. Then 150mg if needed. Infusion: 900mg/24h."},
    {"id": "med-008", "name": "Digoxin", "category": "Cardiac Glycoside", "standard_dose": "0.25-0.5mg", "dilution_es": "0.25mg en 10ml SF", "dilution_en": "0.25mg in 10ml NS", "dilution_pt": "0.25mg em 10ml SF", "route": "IV", "high_alert": False, "notes_2026": "Check K+ before use. Narrow therapeutic window."},
    {"id": "med-009", "name": "Dopamine", "category": "Vasopressor", "standard_dose": "2-20 mcg/kg/min", "dilution_es": "200mg en 100ml SF", "dilution_en": "200mg in 100ml NS", "dilution_pt": "200mg em 100ml SF", "route": "IV Infusion", "high_alert": True, "notes_2026": "Low dose: renal. Medium: cardiac. High: vasopressor."},
    {"id": "med-010", "name": "Esmolol", "category": "Beta-blocker", "standard_dose": "500mcg/kg load", "dilution_es": "Puro", "dilution_en": "Pure", "dilution_pt": "Puro", "route": "IV", "high_alert": False, "notes_2026": "Ultra-short acting. Titrate to effect."},
    {"id": "med-011", "name": "Metoprolol", "category": "Beta-blocker", "standard_dose": "5mg", "dilution_es": "Puro", "dilution_en": "Pure", "dilution_pt": "Puro", "route": "IV", "high_alert": False, "notes_2026": "Max 15mg in 15min. Monitor HR and BP."},
    
    # Anticonvulsants
    {"id": "med-012", "name": "Valproic Acid", "category": "Anticonvulsant", "standard_dose": "20-40mg/kg", "dilution_es": "400mg en 10ml SF", "dilution_en": "400mg in 10ml NS", "dilution_pt": "400mg em 10ml SF", "route": "IV", "high_alert": False, "notes_2026": "Hepatotoxicity risk. Check LFTs."},
    {"id": "med-013", "name": "Phenytoin", "category": "Anticonvulsant", "standard_dose": "15-20mg/kg", "dilution_es": "250mg en 100ml SF", "dilution_en": "250mg in 100ml NS", "dilution_pt": "250mg em 100ml SF", "route": "IV", "high_alert": True, "notes_2026": "Max rate 50mg/min. Monitor ECG. Purple glove syndrome risk."},
    {"id": "med-014", "name": "Levetiracetam", "category": "Anticonvulsant", "standard_dose": "500-1500mg", "dilution_es": "500mg en 100ml SF", "dilution_en": "500mg in 100ml NS", "dilution_pt": "500mg em 100ml SF", "route": "IV", "high_alert": False, "notes_2026": "2026 preferred agent. Fewer interactions."},
    
    # Antibiotics
    {"id": "med-015", "name": "Amoxicillin/Clavulanate", "category": "Antibiotic", "standard_dose": "1.2g", "dilution_es": "En 100ml SF", "dilution_en": "In 100ml NS", "dilution_pt": "Em 100ml SF", "route": "IV", "high_alert": False, "notes_2026": "Infuse over 30min."},
    {"id": "med-016", "name": "Ceftriaxone", "category": "Antibiotic", "standard_dose": "1-2g", "dilution_es": "1g en 10ml SF", "dilution_en": "1g in 10ml NS", "dilution_pt": "1g em 10ml SF", "route": "IV/IM", "high_alert": False, "notes_2026": "DO NOT mix with calcium solutions."},
    {"id": "med-017", "name": "Vancomycin", "category": "Antibiotic", "standard_dose": "15-20mg/kg", "dilution_es": "1g en 250ml SF", "dilution_en": "1g in 250ml NS", "dilution_pt": "1g em 250ml SF", "route": "IV", "high_alert": False, "notes_2026": "Red man syndrome if infused fast. Min 1hr."},
    {"id": "med-018", "name": "Meropenem", "category": "Antibiotic", "standard_dose": "1-2g", "dilution_es": "1g en 100ml SF", "dilution_en": "1g in 100ml NS", "dilution_pt": "1g em 100ml SF", "route": "IV", "high_alert": False, "notes_2026": "Extended infusion 3h preferred for severe sepsis."},
    {"id": "med-019", "name": "Piperacillin/Tazobactam", "category": "Antibiotic", "standard_dose": "4.5g", "dilution_es": "En 100ml SF", "dilution_en": "In 100ml NS", "dilution_pt": "Em 100ml SF", "route": "IV", "high_alert": False, "notes_2026": "Extended infusion 4h for MDR coverage."},
    
    # Critical Care
    {"id": "med-020", "name": "Noradrenaline (Norepinephrine)", "category": "Vasopressor", "standard_dose": "0.1-0.5 mcg/kg/min", "dilution_es": "Puro/Bomba", "dilution_en": "Pure/Pump", "dilution_pt": "Puro/Bomba", "route": "IV Central", "high_alert": True, "notes_2026": "First-line vasopressor in septic shock. Central line preferred."},
    {"id": "med-021", "name": "Labetalol", "category": "Antihypertensive", "standard_dose": "20mg bolus", "dilution_es": "Puro", "dilution_en": "Pure", "dilution_pt": "Puro", "route": "IV", "high_alert": False, "notes_2026": "HTN emergency. Double dose q10min. Max 300mg."},
    {"id": "med-022", "name": "Furosemide", "category": "Diuretic", "standard_dose": "20-80mg", "dilution_es": "Puro", "dilution_en": "Pure", "dilution_pt": "Puro", "route": "IV", "high_alert": False, "notes_2026": "Max rate 4mg/min to avoid ototoxicity."},
    {"id": "med-023", "name": "Magnesium Sulfate", "category": "Electrolyte", "standard_dose": "2g", "dilution_es": "2g en 100ml SF", "dilution_en": "2g in 100ml NS", "dilution_pt": "2g em 100ml SF", "route": "IV", "high_alert": False, "notes_2026": "Eclampsia: 4-6g load. Monitor reflexes."},
    {"id": "med-024", "name": "Potassium Chloride", "category": "Electrolyte", "standard_dose": "10-40mEq", "dilution_es": "DILUCIÓN OBLIGATORIA", "dilution_en": "DILUTION MANDATORY", "dilution_pt": "DILUIÇÃO OBRIGATÓRIA", "route": "IV", "high_alert": True, "notes_2026": "NEVER bolus. Max 10mEq/h peripheral, 20mEq/h central."},
    {"id": "med-025", "name": "Sodium Bicarbonate", "category": "Alkalinizing Agent", "standard_dose": "1mEq/kg", "dilution_es": "Puro", "dilution_en": "Pure", "dilution_pt": "Puro", "route": "IV", "high_alert": False, "notes_2026": "Hyperkalemia: 50mEq. Avoid in DKA unless pH<6.9."},
    
    # Sedation/Antidotes
    {"id": "med-026", "name": "Midazolam", "category": "Sedative", "standard_dose": "1-5mg", "dilution_es": "15mg en 15ml SF", "dilution_en": "15mg in 15ml NS", "dilution_pt": "15mg em 15ml SF", "route": "IV/IM", "high_alert": False, "notes_2026": "Seizures: 10mg IM if no IV. Titrate for sedation."},
    {"id": "med-027", "name": "Propofol", "category": "Anesthetic", "standard_dose": "1-2mg/kg", "dilution_es": "Puro", "dilution_en": "Pure", "dilution_pt": "Puro", "route": "IV", "high_alert": True, "notes_2026": "RSI induction. Causes hypotension. Lipid formulation."},
    {"id": "med-028", "name": "Fentanyl", "category": "Opioid", "standard_dose": "25-100mcg", "dilution_es": "Puro o diluido", "dilution_en": "Pure or diluted", "dilution_pt": "Puro ou diluído", "route": "IV", "high_alert": True, "notes_2026": "100x morphine potency. Chest wall rigidity at high doses."},
    {"id": "med-029", "name": "Naloxone", "category": "Opioid Antagonist", "standard_dose": "0.4-2mg", "dilution_es": "Puro", "dilution_en": "Pure", "dilution_pt": "Puro", "route": "IV/IM/IN", "high_alert": False, "notes_2026": "Titrate to respirations, not consciousness. Redose q2-3min."},
    {"id": "med-030", "name": "Flumazenil", "category": "Benzodiazepine Antagonist", "standard_dose": "0.2mg", "dilution_es": "Puro", "dilution_en": "Pure", "dilution_pt": "Puro", "route": "IV", "high_alert": False, "notes_2026": "Risk of seizures in chronic benzo users. Max 3mg."},
]

# ========================
# MEDICAL PROTOCOLS DATA (37+ MODULES)
# ========================

MEDICAL_PROTOCOLS = [
    # ===== ORIGINAL PROTOCOLS (Updated with English) =====
    {
        "id": "bls-acls-2026",
        "title": "BLS/ACLS 2026",
        "title_pt": "SBV/SAV 2026",
        "title_en": "BLS/ACLS 2026",
        "description": "Soporte Vital Básico y Avanzado según AHA 2026",
        "description_pt": "Suporte Básico e Avançado de Vida segundo AHA 2026",
        "description_en": "Basic and Advanced Life Support per AHA 2026",
        "category": "resuscitation",
        "icon": "heart-pulse",
        "color": "#EF4444",
        "is_premium_only": False,
        "content": """# BLS/ACLS 2026 - Guía Actualizada

## Cadena de Supervivencia 2026
1. **Reconocimiento precoz** y activación del sistema
2. **RCP de alta calidad** inmediata
3. **Desfibrilación** temprana
4. **Soporte vital avanzado** efectivo
5. **Cuidados post-paro** integrados

## RCP de Alta Calidad
- **Frecuencia**: 100-120/min
- **Profundidad**: 5-6 cm adultos
- **Retroceso completo**: permitir expansión
- **Minimizar interrupciones**: <10 seg
- **Relación**: 30:2 (sin vía aérea avanzada)

## Algoritmo de Paro Cardíaco
### Ritmos Desfibrilables (FV/TVSP)
1. Descarga inmediata (bifásica 120-200J)
2. RCP 2 minutos
3. Adrenalina 1mg IV cada 3-5 min
4. Amiodarona 300mg IV

### 5H y 5T
**5H**: Hipoxia, Hipovolemia, H+, Hipo/HiperK, Hipotermia
**5T**: Tensión neumotórax, Taponamiento, Toxinas, Trombosis pulmonar, Trombosis coronaria""",
        "content_pt": """# SBV/SAV 2026 - Guia Atualizado

## Cadeia de Sobrevivência 2026
1. **Reconhecimento precoce** e ativação do sistema
2. **RCP de alta qualidade** imediata
3. **Desfibrilação** precoce
4. **Suporte avançado** efetivo
5. **Cuidados pós-parada** integrados

## RCP de Alta Qualidade
- **Frequência**: 100-120/min
- **Profundidade**: 5-6 cm adultos
- **Retorno completo**: permitir expansão
- **Minimizar interrupções**: <10 seg
- **Relação**: 30:2 (sem via aérea avançada)

## Algoritmo de Parada Cardíaca
### Ritmos Chocáveis (FV/TVSP)
1. Choque imediato (bifásico 120-200J)
2. RCP 2 minutos
3. Adrenalina 1mg IV a cada 3-5 min
4. Amiodarona 300mg IV

### 5H e 5T
**5H**: Hipóxia, Hipovolemia, H+, Hipo/HiperK, Hipotermia
**5T**: Tensão pneumotórax, Tamponamento, Toxinas, Trombose pulmonar, Trombose coronária""",
        "content_en": """# BLS/ACLS 2026 - Updated Guidelines

## Chain of Survival 2026
1. **Early recognition** and system activation
2. **High-quality CPR** immediately
3. **Early defibrillation**
4. **Effective advanced life support**
5. **Integrated post-arrest care**

## High-Quality CPR
- **Rate**: 100-120/min
- **Depth**: 5-6 cm in adults
- **Full recoil**: allow complete chest expansion
- **Minimize interruptions**: <10 sec
- **Ratio**: 30:2 (without advanced airway)

## Cardiac Arrest Algorithm
### Shockable Rhythms (VF/pVT)
1. Immediate shock (biphasic 120-200J)
2. CPR 2 minutes
3. Epinephrine 1mg IV every 3-5 min
4. Amiodarone 300mg IV

### 5 H's and 5 T's
**5 H's**: Hypoxia, Hypovolemia, H+ (acidosis), Hypo/Hyperkalemia, Hypothermia
**5 T's**: Tension pneumothorax, Tamponade, Toxins, Thrombosis pulmonary, Thrombosis coronary"""
    },
    
    # ===== NEW ADVANCED CARDIOLOGY MODULES =====
    {
        "id": "chest-pain-diff-2026",
        "title": "Dolor Torácico: IAM vs Ansiedad",
        "title_pt": "Dor Torácica: IAM vs Ansiedade",
        "title_en": "Chest Pain: MI vs Anxiety",
        "description": "Diferenciación clínica entre infarto y ansiedad",
        "description_pt": "Diferenciação clínica entre infarto e ansiedade",
        "description_en": "Clinical differentiation between MI and anxiety",
        "category": "cardiology",
        "icon": "heart",
        "color": "#DC2626",
        "is_premium_only": False,
        "content": """# Dolor Torácico: IAM vs Ansiedad

## Características del Dolor Isquémico (IAM)
- **Localización**: Retroesternal, irradia a brazo izquierdo, mandíbula
- **Calidad**: Opresivo, "peso en el pecho"
- **Duración**: >20 minutos
- **Factores**: Esfuerzo, no alivia con posición
- **Síntomas**: Disnea, diaforesis, náuseas

## Características del Dolor por Ansiedad
- **Localización**: Puntual, zona precordial
- **Calidad**: Punzante, "pinchazos"
- **Duración**: Segundos a minutos, variable
- **Factores**: Estrés emocional, hiperventilación
- **Síntomas**: Parestesias, mareo, sensación de muerte

## Regla de Oro
> **NUNCA descartar IAM solo por clínica atípica en diabéticos, mujeres o ancianos**

## Algoritmo de Evaluación
1. ECG en <10 minutos
2. Troponinas seriadas
3. Si duda → tratar como IAM""",
        "content_pt": """# Dor Torácica: IAM vs Ansiedade

## Características da Dor Isquêmica (IAM)
- **Localização**: Retroesternal, irradia para braço esquerdo, mandíbula
- **Qualidade**: Opressiva, "peso no peito"
- **Duração**: >20 minutos
- **Fatores**: Esforço, não alivia com posição
- **Sintomas**: Dispneia, diaforese, náuseas

## Características da Dor por Ansiedade
- **Localização**: Pontual, zona precordial
- **Qualidade**: Em pontada, "fisgadas"
- **Duração**: Segundos a minutos, variável
- **Fatores**: Estresse emocional, hiperventilação
- **Sintomas**: Parestesias, tontura, sensação de morte

## Regra de Ouro
> **NUNCA descartar IAM apenas por clínica atípica em diabéticos, mulheres ou idosos**

## Algoritmo de Avaliação
1. ECG em <10 minutos
2. Troponinas seriadas
3. Se dúvida → tratar como IAM""",
        "content_en": """# Chest Pain: MI vs Anxiety

## Ischemic Pain Characteristics (MI)
- **Location**: Retrosternal, radiates to left arm, jaw
- **Quality**: Pressure, "weight on chest"
- **Duration**: >20 minutes
- **Factors**: Exertion, not relieved by position
- **Symptoms**: Dyspnea, diaphoresis, nausea

## Anxiety Pain Characteristics
- **Location**: Focal, precordial area
- **Quality**: Sharp, "stabbing"
- **Duration**: Seconds to minutes, variable
- **Factors**: Emotional stress, hyperventilation
- **Symptoms**: Paresthesias, dizziness, sense of doom

## Golden Rule
> **NEVER rule out MI based on atypical presentation in diabetics, women, or elderly**

## Evaluation Algorithm
1. ECG within 10 minutes
2. Serial troponins
3. If in doubt → treat as MI"""
    },
    {
        "id": "ecg-mastery-2026",
        "title": "ECG: Triángulo de Einthoven",
        "title_pt": "ECG: Triângulo de Einthoven",
        "title_en": "ECG: Einthoven's Triangle",
        "description": "Colocación de derivaciones y vectores cardíacos",
        "description_pt": "Colocação de derivações e vetores cardíacos",
        "description_en": "Lead placement and cardiac vectors",
        "category": "cardiology",
        "icon": "activity",
        "color": "#7C3AED",
        "is_premium_only": True,
        "content": """# ECG: Triángulo de Einthoven

[DIAGRAM_PLACEHOLDER: ecg_einthoven_triangle.png]

## Derivaciones de Extremidades
- **DI**: Brazo derecho (-) → Brazo izquierdo (+)
- **DII**: Brazo derecho (-) → Pierna izquierda (+)
- **DIII**: Brazo izquierdo (-) → Pierna izquierda (+)

## Derivaciones Aumentadas
- **aVR**: Ve hacia el hombro derecho
- **aVL**: Ve hacia el hombro izquierdo
- **aVF**: Ve hacia los pies

## Derivaciones Precordiales
- **V1**: 4º EIC derecho, línea paraesternal
- **V2**: 4º EIC izquierdo, línea paraesternal
- **V3**: Entre V2 y V4
- **V4**: 5º EIC, línea medioclavicular
- **V5**: 5º EIC, línea axilar anterior
- **V6**: 5º EIC, línea axilar media

## Eje Cardíaco Normal
- Entre -30° y +90°
- **Desviación izquierda**: <-30°
- **Desviación derecha**: >+90°""",
        "content_pt": """# ECG: Triângulo de Einthoven

[DIAGRAM_PLACEHOLDER: ecg_einthoven_triangle.png]

## Derivações de Extremidades
- **DI**: Braço direito (-) → Braço esquerdo (+)
- **DII**: Braço direito (-) → Perna esquerda (+)
- **DIII**: Braço esquerdo (-) → Perna esquerda (+)

## Derivações Aumentadas
- **aVR**: Olha para o ombro direito
- **aVL**: Olha para o ombro esquerdo
- **aVF**: Olha para os pés

## Derivações Precordiais
- **V1**: 4º EIC direito, linha paraesternal
- **V2**: 4º EIC esquerdo, linha paraesternal
- **V3**: Entre V2 e V4
- **V4**: 5º EIC, linha hemiclavicular
- **V5**: 5º EIC, linha axilar anterior
- **V6**: 5º EIC, linha axilar média

## Eixo Cardíaco Normal
- Entre -30° e +90°
- **Desvio esquerdo**: <-30°
- **Desvio direito**: >+90°""",
        "content_en": """# ECG: Einthoven's Triangle

[DIAGRAM_PLACEHOLDER: ecg_einthoven_triangle.png]

## Limb Leads
- **Lead I**: Right arm (-) → Left arm (+)
- **Lead II**: Right arm (-) → Left leg (+)
- **Lead III**: Left arm (-) → Left leg (+)

## Augmented Leads
- **aVR**: Views toward right shoulder
- **aVL**: Views toward left shoulder
- **aVF**: Views toward feet

## Precordial Leads
- **V1**: 4th ICS right, parasternal
- **V2**: 4th ICS left, parasternal
- **V3**: Between V2 and V4
- **V4**: 5th ICS, midclavicular line
- **V5**: 5th ICS, anterior axillary line
- **V6**: 5th ICS, midaxillary line

## Normal Cardiac Axis
- Between -30° and +90°
- **Left axis deviation**: <-30°
- **Right axis deviation**: >+90°"""
    },
    {
        "id": "afib-2026",
        "title": "Fibrilación Auricular",
        "title_pt": "Fibrilação Atrial",
        "title_en": "Atrial Fibrillation",
        "description": "Control de ritmo vs frecuencia 2026",
        "description_pt": "Controle de ritmo vs frequência 2026",
        "description_en": "Rate vs rhythm control 2026",
        "category": "cardiology",
        "icon": "pulse",
        "color": "#F59E0B",
        "is_premium_only": True,
        "content": """# Fibrilación Auricular 2026

## Clasificación
- **Paroxística**: <7 días, autolimitada
- **Persistente**: >7 días
- **Permanente**: Aceptada, sin intentos de cardioversión

## Control de Frecuencia (Objetivo: FC <110)
### Primera línea
- **Betabloqueantes**: Metoprolol 5mg IV
- **Calcioantagonistas**: Diltiazem 0.25mg/kg IV

### Segunda línea
- **Digoxina**: Si IC asociada
- **Amiodarona**: Si inestabilidad

## Control de Ritmo
### Cardioversión Eléctrica
- **Indicaciones**: Inestabilidad hemodinámica
- **Precaución**: >48h = riesgo embólico

### Cardioversión Farmacológica
- **Flecainida**: FA reciente, sin cardiopatía
- **Amiodarona**: Con cardiopatía estructural

## Anticoagulación - CHA₂DS₂-VASc
| Score | Riesgo | Conducta |
|-------|--------|----------|
| 0 | Bajo | Ninguna |
| 1 | Intermedio | Considerar ACO |
| ≥2 | Alto | ACO indicada |""",
        "content_pt": """# Fibrilação Atrial 2026

## Classificação
- **Paroxística**: <7 dias, autolimitada
- **Persistente**: >7 dias
- **Permanente**: Aceita, sem tentativas de cardioversão

## Controle de Frequência (Objetivo: FC <110)
### Primeira linha
- **Betabloqueadores**: Metoprolol 5mg IV
- **Bloqueadores de cálcio**: Diltiazem 0.25mg/kg IV

### Segunda linha
- **Digoxina**: Se IC associada
- **Amiodarona**: Se instabilidade

## Controle de Ritmo
### Cardioversão Elétrica
- **Indicações**: Instabilidade hemodinâmica
- **Precaução**: >48h = risco embólico

### Cardioversão Farmacológica
- **Flecainida**: FA recente, sem cardiopatia
- **Amiodarona**: Com cardiopatia estrutural

## Anticoagulação - CHA₂DS₂-VASc
| Score | Risco | Conduta |
|-------|-------|---------|
| 0 | Baixo | Nenhuma |
| 1 | Intermediário | Considerar ACO |
| ≥2 | Alto | ACO indicada |""",
        "content_en": """# Atrial Fibrillation 2026

## Classification
- **Paroxysmal**: <7 days, self-terminating
- **Persistent**: >7 days
- **Permanent**: Accepted, no cardioversion attempts

## Rate Control (Target: HR <110)
### First line
- **Beta-blockers**: Metoprolol 5mg IV
- **Calcium channel blockers**: Diltiazem 0.25mg/kg IV

### Second line
- **Digoxin**: If associated HF
- **Amiodarone**: If unstable

## Rhythm Control
### Electrical Cardioversion
- **Indications**: Hemodynamic instability
- **Caution**: >48h = embolic risk

### Pharmacological Cardioversion
- **Flecainide**: Recent AF, no structural heart disease
- **Amiodarone**: With structural heart disease

## Anticoagulation - CHA₂DS₂-VASc
| Score | Risk | Action |
|-------|------|--------|
| 0 | Low | None |
| 1 | Intermediate | Consider OAC |
| ≥2 | High | OAC indicated |"""
    },
    {
        "id": "hyperkalemia-2026",
        "title": "Hiperpotasemia: ECG de Alerta",
        "title_pt": "Hipercalemia: ECG de Alerta",
        "title_en": "Hyperkalemia: Warning ECG Signs",
        "description": "Signos ECG tempranos y tratamiento urgente",
        "description_pt": "Sinais ECG precoces e tratamento urgente",
        "description_en": "Early ECG signs and urgent treatment",
        "category": "cardiology",
        "icon": "warning",
        "color": "#DC2626",
        "is_premium_only": False,
        "content": """# Hiperpotasemia: Signos ECG

## Progresión de Cambios ECG
### K+ 5.5-6.5 mEq/L
- **Ondas T picudas** (primer signo)
- QT acortado

### K+ 6.5-7.5 mEq/L
- Aplanamiento onda P
- PR prolongado
- QRS ensanchado

### K+ >7.5 mEq/L
- **Onda sinusoidal**
- FV/Asistolia inminente

## Tratamiento de Emergencia

### 1. Estabilización de Membrana
- **Gluconato cálcico 10%**: 10ml IV en 2-3 min
- Efecto inmediato, duración 30-60 min

### 2. Redistribución Intracelular
- **Insulina + Glucosa**: 10U insulina + 25g glucosa
- **Salbutamol**: 10-20mg nebulizado
- **Bicarbonato**: Si acidosis (pH <7.2)

### 3. Eliminación
- **Furosemida**: 40-80mg IV
- **Diálisis**: Si refractario o K+ >7

> ⚠️ **ALERTA**: Con cualquier cambio ECG = tratamiento inmediato""",
        "content_pt": """# Hipercalemia: Sinais ECG

## Progressão das Alterações ECG
### K+ 5.5-6.5 mEq/L
- **Ondas T apiculadas** (primeiro sinal)
- QT encurtado

### K+ 6.5-7.5 mEq/L
- Achatamento onda P
- PR prolongado
- QRS alargado

### K+ >7.5 mEq/L
- **Onda sinusoidal**
- FV/Assistolia iminente

## Tratamento de Emergência

### 1. Estabilização de Membrana
- **Gluconato de cálcio 10%**: 10ml IV em 2-3 min
- Efeito imediato, duração 30-60 min

### 2. Redistribuição Intracelular
- **Insulina + Glicose**: 10U insulina + 25g glicose
- **Salbutamol**: 10-20mg nebulizado
- **Bicarbonato**: Se acidose (pH <7.2)

### 3. Eliminação
- **Furosemida**: 40-80mg IV
- **Diálise**: Se refratário ou K+ >7

> ⚠️ **ALERTA**: Com qualquer alteração ECG = tratamento imediato""",
        "content_en": """# Hyperkalemia: ECG Warning Signs

## Progression of ECG Changes
### K+ 5.5-6.5 mEq/L
- **Peaked T waves** (first sign)
- Shortened QT

### K+ 6.5-7.5 mEq/L
- Flattened P waves
- Prolonged PR
- Widened QRS

### K+ >7.5 mEq/L
- **Sine wave pattern**
- VF/Asystole imminent

## Emergency Treatment

### 1. Membrane Stabilization
- **Calcium gluconate 10%**: 10ml IV over 2-3 min
- Immediate effect, lasts 30-60 min

### 2. Intracellular Redistribution
- **Insulin + Glucose**: 10U insulin + 25g glucose
- **Albuterol**: 10-20mg nebulized
- **Bicarbonate**: If acidosis (pH <7.2)

### 3. Elimination
- **Furosemide**: 40-80mg IV
- **Dialysis**: If refractory or K+ >7

> ⚠️ **ALERT**: Any ECG change = immediate treatment"""
    },
    
    # ===== CRITICAL CARE & SHOCK =====
    {
        "id": "sbar-2026",
        "title": "Método SBAR",
        "title_pt": "Método SBAR",
        "title_en": "SBAR Method",
        "description": "Comunicación estructurada de urgencias",
        "description_pt": "Comunicação estruturada de emergências",
        "description_en": "Structured emergency communication",
        "category": "critical_care",
        "icon": "chatbubbles",
        "color": "#0EA5E9",
        "is_premium_only": False,
        "content": """# Método SBAR - Comunicación de Urgencias

[DIAGRAM_PLACEHOLDER: sbar_communication.png]

## S - Situación
"Soy [nombre], enfermero/a de [unidad].
Llamo por el paciente [nombre] de la habitación [X].
El problema es [descripción breve]."

## B - Background (Antecedentes)
"El paciente ingresó por [motivo].
Tiene antecedentes de [enfermedades relevantes].
Su tratamiento actual incluye [medicamentos clave]."

## A - Assessment (Evaluación)
"Los signos vitales actuales son:
- PA: XX/XX, FC: XX, FR: XX, SatO2: XX%
Creo que el problema es [tu evaluación].
He realizado [intervenciones]."

## R - Recommendation (Recomendación)
"Necesito que [acción específica].
¿Podría venir a valorar al paciente?
¿Alguna orden que pueda anticipar?"

## Ejemplo Práctico
> Soy Ana, enfermera de urgencias. Llamo por el Sr. García, box 3, varón de 65 años con dolor torácico. Ingresó hace 30 minutos, es diabético e hipertenso. Ahora tiene PA 90/60, FC 110, sudoración profusa. Creo que puede ser un infarto. He puesto oxígeno y canalizado vía. Necesito que venga urgente y confirme si activamos código infarto.""",
        "content_pt": """# Método SBAR - Comunicação de Emergências

[DIAGRAM_PLACEHOLDER: sbar_communication.png]

## S - Situação
"Sou [nome], enfermeiro/a da [unidade].
Ligo pelo paciente [nome] do quarto [X].
O problema é [descrição breve]."

## B - Background (Antecedentes)
"O paciente foi internado por [motivo].
Tem antecedentes de [doenças relevantes].
Seu tratamento atual inclui [medicamentos-chave]."

## A - Assessment (Avaliação)
"Os sinais vitais atuais são:
- PA: XX/XX, FC: XX, FR: XX, SatO2: XX%
Acredito que o problema é [sua avaliação].
Realizei [intervenções]."

## R - Recommendation (Recomendação)
"Preciso que [ação específica].
Poderia vir avaliar o paciente?
Alguma prescrição que possa antecipar?"

## Exemplo Prático
> Sou Ana, enfermeira da emergência. Ligo pelo Sr. Garcia, box 3, homem de 65 anos com dor torácica. Foi admitido há 30 minutos, é diabético e hipertenso. Agora tem PA 90/60, FC 110, sudorese profusa. Acredito que pode ser um infarto. Coloquei oxigênio e peguei acesso. Preciso que venha urgente e confirme se ativamos código infarto.""",
        "content_en": """# SBAR Method - Emergency Communication

[DIAGRAM_PLACEHOLDER: sbar_communication.png]

## S - Situation
"I'm [name], nurse from [unit].
I'm calling about patient [name] in room [X].
The problem is [brief description]."

## B - Background
"The patient was admitted for [reason].
They have a history of [relevant conditions].
Current treatment includes [key medications]."

## A - Assessment
"Current vital signs are:
- BP: XX/XX, HR: XX, RR: XX, SpO2: XX%
I think the problem is [your assessment].
I have done [interventions]."

## R - Recommendation
"I need you to [specific action].
Could you come evaluate the patient?
Any orders I should anticipate?"

## Practical Example
> "I'm Ana, ER nurse. I'm calling about Mr. Garcia, bay 3, 65-year-old male with chest pain. Admitted 30 minutes ago, diabetic and hypertensive. Now has BP 90/60, HR 110, profuse sweating. I think this could be an MI. I've started oxygen and IV access. I need you to come urgently and confirm if we activate STEMI alert.""""""
    },
    {
        "id": "gasometry-2026",
        "title": "Gasometría: Interpretación",
        "title_pt": "Gasometria: Interpretação",
        "title_en": "Blood Gas: Interpretation",
        "description": "Fórmulas de compensación y diagnóstico",
        "description_pt": "Fórmulas de compensação e diagnóstico",
        "description_en": "Compensation formulas and diagnosis",
        "category": "critical_care",
        "icon": "flask",
        "color": "#8B5CF6",
        "is_premium_only": True,
        "content": """# Gasometría Arterial 2026

[DIAGRAM_PLACEHOLDER: gasometry_interpretation.png]

## Valores Normales
| Parámetro | Rango Normal |
|-----------|--------------|
| pH | 7.35 - 7.45 |
| pCO2 | 35 - 45 mmHg |
| HCO3 | 22 - 26 mEq/L |
| pO2 | 80 - 100 mmHg |

## Algoritmo de Interpretación

### Paso 1: ¿Acidemia o Alcalemia?
- pH < 7.35 = Acidemia
- pH > 7.45 = Alcalemia

### Paso 2: ¿Respiratoria o Metabólica?
- **Respiratoria**: pCO2 alterado
- **Metabólica**: HCO3 alterado

### Paso 3: Compensación

#### Fórmula de Winter (Acidosis Metabólica)
> **pCO2 esperado = (1.5 x HCO3) + 8 (+/-2)**

- Si pCO2 medido > esperado máx = Acidosis respiratoria agregada
- Si pCO2 medido < esperado mín = Alcalosis respiratoria agregada

#### Anion Gap
> **AG = Na - (Cl + HCO3)**
- Normal: 8-12 mEq/L
- AG elevado (>12): MUDPILES
  - Metanol, Uremia, DKA, Propylene glycol, INH/Iron, Lactato, Etilenglicol, Salicilatos

## Casos Clínicos Rápidos
| pH | pCO2 | HCO3 | Diagnóstico |
|----|------|------|-------------|
| 7.28 | 60 | 28 | Acidosis respiratoria aguda |
| 7.32 | 60 | 32 | Acidosis respiratoria crónica |
| 7.25 | 25 | 12 | Acidosis metabólica compensada |""",
        "content_pt": """# Gasometria Arterial 2026

[DIAGRAM_PLACEHOLDER: gasometry_interpretation.png]

## Valores Normais
| Parâmetro | Faixa Normal |
|-----------|--------------|
| pH | 7.35 - 7.45 |
| pCO2 | 35 - 45 mmHg |
| HCO3 | 22 - 26 mEq/L |
| pO2 | 80 - 100 mmHg |

## Algoritmo de Interpretação

### Passo 1: Acidemia ou Alcalemia?
- pH < 7.35 = Acidemia
- pH > 7.45 = Alcalemia

### Passo 2: Respiratória ou Metabólica?
- **Respiratória**: pCO2 alterado
- **Metabólica**: HCO3 alterado

### Passo 3: Compensação

#### Fórmula de Winter (Acidose Metabólica)
> **pCO2 esperado = (1.5 x HCO3) + 8 (+/-2)**

- Se pCO2 medido > esperado máx = Acidose respiratória agregada
- Se pCO2 medido < esperado mín = Alcalose respiratória agregada

#### Ânion Gap
> **AG = Na - (Cl + HCO3)**
- Normal: 8-12 mEq/L
- AG elevado (>12): MUDPILES
  - Metanol, Uremia, DKA, Propileno glicol, INH/Ferro, Lactato, Etilenoglicol, Salicilatos""",
        "content_en": """# Arterial Blood Gas 2026

[DIAGRAM_PLACEHOLDER: gasometry_interpretation.png]

## Normal Values
| Parameter | Normal Range |
|-----------|--------------|
| pH | 7.35 - 7.45 |
| pCO2 | 35 - 45 mmHg |
| HCO3 | 22 - 26 mEq/L |
| pO2 | 80 - 100 mmHg |

## Interpretation Algorithm

### Step 1: Acidemia or Alkalemia?
- pH < 7.35 = Acidemia
- pH > 7.45 = Alkalemia

### Step 2: Respiratory or Metabolic?
- **Respiratory**: pCO2 abnormal
- **Metabolic**: HCO3 abnormal

### Step 3: Compensation

#### Winter's Formula (Metabolic Acidosis)
> **Expected pCO2 = (1.5 x HCO3) + 8 (+/-2)**

- If measured pCO2 > expected max = Concomitant respiratory acidosis
- If measured pCO2 < expected min = Concomitant respiratory alkalosis

#### Anion Gap
> **AG = Na - (Cl + HCO3)**
- Normal: 8-12 mEq/L
- Elevated AG (>12): MUDPILES
  - Methanol, Uremia, DKA, Propylene glycol, INH/Iron, Lactate, Ethylene glycol, Salicylates"""
    },
    {
        "id": "vasoactive-drugs-2026",
        "title": "Drogas Vasoactivas",
        "title_pt": "Drogas Vasoativas",
        "title_en": "Vasoactive Drugs",
        "description": "Noradrenalina, Dopamina, Dobutamina: titulación",
        "description_pt": "Noradrenalina, Dopamina, Dobutamina: titulação",
        "description_en": "Norepinephrine, Dopamine, Dobutamine: titration",
        "category": "critical_care",
        "icon": "water",
        "color": "#DC2626",
        "is_premium_only": True,
        "content": """# Drogas Vasoactivas 2026

## Noradrenalina (Primera línea en shock séptico)
### Preparación
- 8mg en 250ml D5W = 32 mcg/ml
- O 4mg en 250ml = 16 mcg/ml

### Dosis
- **Inicio**: 0.05-0.1 mcg/kg/min
- **Mantenimiento**: 0.1-0.5 mcg/kg/min
- **Máximo**: 2 mcg/kg/min

### ⚠️ Precauciones
- Vía central preferida
- Extravasación = necrosis tisular
- Monitorizar PA invasiva

## Dopamina
### Efectos por Dosis
| Dosis (mcg/kg/min) | Efecto |
|--------------------|--------|
| 1-3 | "Renal" - vasodilatación |
| 3-10 | β1 - Inotrópico |
| >10 | α1 - Vasoconstrictor |

### Preparación
- 200mg en 250ml = 800 mcg/ml

## Dobutamina (Shock cardiogénico)
### Preparación
- 250mg en 250ml = 1000 mcg/ml

### Dosis
- **Inicio**: 2.5 mcg/kg/min
- **Mantenimiento**: 5-20 mcg/kg/min

### Indicaciones
- Bajo gasto cardíaco
- IC aguda descompensada
- Post-paro con disfunción miocárdica

> ⚠️ **REGLA DE ORO**: Siempre optimizar volumen ANTES de iniciar vasopresores""",
        "content_pt": """# Drogas Vasoativas 2026

## Noradrenalina (Primeira linha no choque séptico)
### Preparação
- 8mg em 250ml SG5% = 32 mcg/ml
- Ou 4mg em 250ml = 16 mcg/ml

### Dose
- **Início**: 0.05-0.1 mcg/kg/min
- **Manutenção**: 0.1-0.5 mcg/kg/min
- **Máximo**: 2 mcg/kg/min

### ⚠️ Precauções
- Via central preferida
- Extravasamento = necrose tecidual
- Monitorar PA invasiva

## Dopamina
### Efeitos por Dose
| Dose (mcg/kg/min) | Efeito |
|-------------------|--------|
| 1-3 | "Renal" - vasodilatação |
| 3-10 | β1 - Inotrópico |
| >10 | α1 - Vasoconstritor |

## Dobutamina (Choque cardiogênico)
### Dose
- **Início**: 2.5 mcg/kg/min
- **Manutenção**: 5-20 mcg/kg/min

> ⚠️ **REGRA DE OURO**: Sempre otimizar volume ANTES de iniciar vasopressores""",
        "content_en": """# Vasoactive Drugs 2026

## Norepinephrine (First line in septic shock)
### Preparation
- 8mg in 250ml D5W = 32 mcg/ml
- Or 4mg in 250ml = 16 mcg/ml

### Dosing
- **Start**: 0.05-0.1 mcg/kg/min
- **Maintenance**: 0.1-0.5 mcg/kg/min
- **Maximum**: 2 mcg/kg/min

### ⚠️ Precautions
- Central line preferred
- Extravasation = tissue necrosis
- Invasive BP monitoring

## Dopamine
### Dose-Dependent Effects
| Dose (mcg/kg/min) | Effect |
|-------------------|--------|
| 1-3 | "Renal" - vasodilation |
| 3-10 | β1 - Inotropic |
| >10 | α1 - Vasoconstrictor |

## Dobutamine (Cardiogenic shock)
### Dosing
- **Start**: 2.5 mcg/kg/min
- **Maintenance**: 5-20 mcg/kg/min

### Indications
- Low cardiac output
- Acute decompensated HF
- Post-arrest myocardial dysfunction

> ⚠️ **GOLDEN RULE**: Always optimize volume BEFORE starting vasopressors"""
    },
    {
        "id": "dka-hhs-2026",
        "title": "CAD y EHH",
        "title_pt": "CAD e EHH",
        "title_en": "DKA and HHS",
        "description": "Cetoacidosis diabética y Estado Hiperosmolar",
        "description_pt": "Cetoacidose diabética e Estado Hiperosmolar",
        "description_en": "Diabetic Ketoacidosis and Hyperosmolar State",
        "category": "critical_care",
        "icon": "water",
        "color": "#F59E0B",
        "is_premium_only": True,
        "content": """# CAD y EHH 2026

## Diferenciación Diagnóstica

| Parámetro | CAD | EHH |
|-----------|-----|-----|
| Glucosa | >250 | >600 |
| pH | <7.3 | >7.3 |
| HCO3 | <18 | >18 |
| Cetonas | +++ | +/- |
| Osm | Variable | >320 |
| Anion Gap | Elevado | Normal |

## Tratamiento CAD

### 1. Fluidos
- **Hora 1**: SF 0.9% 1-1.5L
- **Horas 2-4**: 250-500ml/h
- Cambiar a D5W cuando glucosa <250

### 2. Insulina
- **Bolo**: 0.1 U/kg IV (opcional)
- **Infusión**: 0.1 U/kg/h
- Reducir a 0.05 U/kg/h cuando glucosa <250

### 3. Potasio
| K+ sérico | Acción |
|-----------|--------|
| <3.3 | Reponer K+ ANTES de insulina |
| 3.3-5.3 | 20-40 mEq/L en fluidos |
| >5.3 | No agregar K+, monitorizar |

### 4. Bicarbonato
- **Solo si pH <6.9**: 100mEq en 400ml en 2h

## Criterios de Resolución CAD
- pH >7.3
- HCO3 >18
- AG <12
- Glucosa <200""",
        "content_pt": """# CAD e EHH 2026

## Diferenciação Diagnóstica

| Parâmetro | CAD | EHH |
|-----------|-----|-----|
| Glicose | >250 | >600 |
| pH | <7.3 | >7.3 |
| HCO3 | <18 | >18 |
| Cetonas | +++ | +/- |
| Osm | Variável | >320 |
| Ânion Gap | Elevado | Normal |

## Tratamento CAD

### 1. Fluidos
- **Hora 1**: SF 0.9% 1-1.5L
- **Horas 2-4**: 250-500ml/h
- Mudar para SG5% quando glicose <250

### 2. Insulina
- **Bolus**: 0.1 U/kg IV (opcional)
- **Infusão**: 0.1 U/kg/h
- Reduzir para 0.05 U/kg/h quando glicose <250

### 3. Potássio
| K+ sérico | Ação |
|-----------|------|
| <3.3 | Repor K+ ANTES da insulina |
| 3.3-5.3 | 20-40 mEq/L nos fluidos |
| >5.3 | Não adicionar K+, monitorar |

## Critérios de Resolução CAD
- pH >7.3
- HCO3 >18
- AG <12
- Glicose <200""",
        "content_en": """# DKA and HHS 2026

## Diagnostic Differentiation

| Parameter | DKA | HHS |
|-----------|-----|-----|
| Glucose | >250 | >600 |
| pH | <7.3 | >7.3 |
| HCO3 | <18 | >18 |
| Ketones | +++ | +/- |
| Osm | Variable | >320 |
| Anion Gap | Elevated | Normal |

## DKA Treatment

### 1. Fluids
- **Hour 1**: NS 0.9% 1-1.5L
- **Hours 2-4**: 250-500ml/h
- Switch to D5W when glucose <250

### 2. Insulin
- **Bolus**: 0.1 U/kg IV (optional)
- **Infusion**: 0.1 U/kg/h
- Reduce to 0.05 U/kg/h when glucose <250

### 3. Potassium
| Serum K+ | Action |
|----------|--------|
| <3.3 | Replace K+ BEFORE insulin |
| 3.3-5.3 | Add 20-40 mEq/L to fluids |
| >5.3 | Don't add K+, monitor |

### 4. Bicarbonate
- **Only if pH <6.9**: 100mEq in 400ml over 2h

## DKA Resolution Criteria
- pH >7.3
- HCO3 >18
- AG <12
- Glucose <200"""
    },
    {
        "id": "anaphylaxis-2026",
        "title": "Anafilaxia: Adrenalina IM",
        "title_pt": "Anafilaxia: Adrenalina IM",
        "title_en": "Anaphylaxis: IM Epinephrine",
        "description": "Cuándo y cómo administrar adrenalina",
        "description_pt": "Quando e como administrar adrenalina",
        "description_en": "When and how to give epinephrine",
        "category": "critical_care",
        "icon": "alert",
        "color": "#EF4444",
        "is_premium_only": False,
        "content": """# Anafilaxia 2026

## Criterios Diagnósticos (≥1)
1. Inicio agudo (min-horas) con afectación cutánea + respiratoria O hipotensión
2. ≥2 de: cutáneo, respiratorio, GI, cardiovascular tras exposición a alérgeno probable
3. Hipotensión tras exposición a alérgeno conocido

## Adrenalina IM - PRIMERA LÍNEA

### Dosis
| Edad | Dosis |
|------|-------|
| Adulto | 0.3-0.5mg (0.3-0.5ml de 1:1000) |
| Niño >30kg | 0.3mg |
| Niño 15-30kg | 0.15mg |
| Niño <15kg | 0.01mg/kg |

### Técnica
1. **Sitio**: Tercio medio del muslo, cara anterolateral
2. **Aguja**: 90° respecto a la piel
3. **Repetir**: cada 5-15 min si no mejora

## ⚠️ ERRORES COMUNES
- ❌ Dar antihistamínico primero
- ❌ Dar subcutánea (absorción lenta)
- ❌ No repetir dosis si no mejora
- ❌ Esperar a que empeore

## Tratamiento Complementario
1. Posición Trendelenburg (si no disnea)
2. O2 alto flujo
3. Fluidos IV 1-2L rápido
4. Antihistamínicos (adjunto, NO sustituto)
5. Corticoides (prevención bifásica)

## Observación
- **Mínimo 6-8h** tras resolución
- **24h** si severa o historia de reacción bifásica""",
        "content_pt": """# Anafilaxia 2026

## Critérios Diagnósticos (≥1)
1. Início agudo (min-horas) com envolvimento cutâneo + respiratório OU hipotensão
2. ≥2 de: cutâneo, respiratório, GI, cardiovascular após exposição a alérgeno provável
3. Hipotensão após exposição a alérgeno conhecido

## Adrenalina IM - PRIMEIRA LINHA

### Dose
| Idade | Dose |
|-------|------|
| Adulto | 0.3-0.5mg (0.3-0.5ml de 1:1000) |
| Criança >30kg | 0.3mg |
| Criança 15-30kg | 0.15mg |
| Criança <15kg | 0.01mg/kg |

### Técnica
1. **Local**: Terço médio da coxa, face anterolateral
2. **Agulha**: 90° em relação à pele
3. **Repetir**: cada 5-15 min se não melhorar

## ⚠️ ERROS COMUNS
- ❌ Dar anti-histamínico primeiro
- ❌ Dar subcutânea (absorção lenta)
- ❌ Não repetir dose se não melhorar
- ❌ Esperar piorar

## Observação
- **Mínimo 6-8h** após resolução
- **24h** se severa ou história de reação bifásica""",
        "content_en": """# Anaphylaxis 2026

## Diagnostic Criteria (≥1)
1. Acute onset (min-hours) with skin involvement + respiratory OR hypotension
2. ≥2 of: skin, respiratory, GI, cardiovascular after exposure to likely allergen
3. Hypotension after exposure to known allergen

## IM Epinephrine - FIRST LINE

### Dosing
| Age | Dose |
|-----|------|
| Adult | 0.3-0.5mg (0.3-0.5ml of 1:1000) |
| Child >30kg | 0.3mg |
| Child 15-30kg | 0.15mg |
| Child <15kg | 0.01mg/kg |

### Technique
1. **Site**: Middle third of thigh, anterolateral
2. **Needle**: 90° to skin
3. **Repeat**: every 5-15 min if no improvement

## ⚠️ COMMON MISTAKES
- ❌ Giving antihistamine first
- ❌ Giving subcutaneously (slow absorption)
- ❌ Not repeating dose if no improvement
- ❌ Waiting for worsening

## Adjunct Treatment
1. Trendelenburg position (if no dyspnea)
2. High-flow O2
3. IV fluids 1-2L rapid
4. Antihistamines (adjunct, NOT substitute)
5. Corticosteroids (biphasic prevention)

## Observation
- **Minimum 6-8h** after resolution
- **24h** if severe or history of biphasic reaction"""
    },
    
    # ===== PEDIATRICS & TRAUMA =====
    {
        "id": "pediatric-pat-2026",
        "title": "Triángulo de Evaluación Pediátrica",
        "title_pt": "Triângulo de Avaliação Pediátrica",
        "title_en": "Pediatric Assessment Triangle",
        "description": "PAT: Apariencia, Respiración, Circulación",
        "description_pt": "TAP: Aparência, Respiração, Circulação",
        "description_en": "PAT: Appearance, Breathing, Circulation",
        "category": "pediatrics",
        "icon": "body",
        "color": "#10B981",
        "is_premium_only": False,
        "content": """# Triángulo de Evaluación Pediátrica (PAT)

[DIAGRAM_PLACEHOLDER: pediatric_assessment_triangle.png]

## A - Apariencia (TICLS)
- **T**ono: ¿Hipotónico, rígido?
- **I**nteractividad: ¿Responde al entorno?
- **C**onsolabilidad: ¿Se calma con padres?
- **L**enguaje/Llanto: ¿Fuerte, débil?
- **S**eguimiento visual: ¿Sigue objetos?

## B - Breathing (Trabajo Respiratorio)
- Tiraje intercostal/subcostal
- Aleteo nasal
- Cabeceo
- Posición de trípode
- Ruidos audibles (estridor, sibilancias)

## C - Circulación (Color de piel)
- Palidez
- Cianosis
- Moteado/Livedo
- Tiempo de llenado capilar

## Interpretación

| Apariencia | Respiración | Circulación | Estado |
|------------|-------------|-------------|--------|
| Normal | Normal | Normal | Estable |
| Anormal | Normal | Normal | Disfunción SNC |
| Normal | Anormal | Normal | Dificultad respiratoria |
| Anormal | Anormal | Normal | Falla respiratoria |
| Normal | Normal | Anormal | Shock compensado |
| Anormal | Normal | Anormal | Shock descompensado |
| Anormal | Anormal | Anormal | Falla cardiopulmonar |

## Signos de Alarma
- Apariencia anormal = SIEMPRE preocupante
- Evaluar en <30 segundos
- No requiere equipamiento""",
        "content_pt": """# Triângulo de Avaliação Pediátrica (TAP)

[DIAGRAM_PLACEHOLDER: pediatric_assessment_triangle.png]

## A - Aparência (TICLS)
- **T**ônus: Hipotônico, rígido?
- **I**nteratividade: Responde ao ambiente?
- **C**onsolabilidade: Se acalma com os pais?
- **L**inguagem/Choro: Forte, fraco?
- **S**eguimento visual: Segue objetos?

## B - Breathing (Trabalho Respiratório)
- Tiragem intercostal/subcostal
- Batimento de asa nasal
- Head bobbing
- Posição de tripé
- Ruídos audíveis (estridor, sibilos)

## C - Circulação (Cor da pele)
- Palidez
- Cianose
- Mosqueado/Livedo
- Tempo de enchimento capilar

## Interpretação
| Aparência | Respiração | Circulação | Estado |
|-----------|------------|------------|--------|
| Normal | Normal | Normal | Estável |
| Anormal | Normal | Normal | Disfunção SNC |
| Normal | Anormal | Normal | Desconforto respiratório |
| Anormal | Anormal | Normal | Falência respiratória |
| Normal | Normal | Anormal | Choque compensado |
| Anormal | Normal | Anormal | Choque descompensado |""",
        "content_en": """# Pediatric Assessment Triangle (PAT)

[DIAGRAM_PLACEHOLDER: pediatric_assessment_triangle.png]

## A - Appearance (TICLS)
- **T**one: Hypotonic, rigid?
- **I**nteractiveness: Responds to environment?
- **C**onsolability: Calms with parents?
- **L**ook/Cry: Strong, weak?
- **S**peech/Gaze: Follows objects?

## B - Breathing (Work of Breathing)
- Intercostal/subcostal retractions
- Nasal flaring
- Head bobbing
- Tripod position
- Audible sounds (stridor, wheezing)

## C - Circulation (Skin Color)
- Pallor
- Cyanosis
- Mottling/Livedo
- Capillary refill time

## Interpretation
| Appearance | Breathing | Circulation | Status |
|------------|-----------|-------------|--------|
| Normal | Normal | Normal | Stable |
| Abnormal | Normal | Normal | CNS dysfunction |
| Normal | Abnormal | Normal | Respiratory distress |
| Abnormal | Abnormal | Normal | Respiratory failure |
| Normal | Normal | Abnormal | Compensated shock |
| Abnormal | Normal | Abnormal | Decompensated shock |
| Abnormal | Abnormal | Abnormal | Cardiopulmonary failure |

## Warning Signs
- Abnormal appearance = ALWAYS concerning
- Assess in <30 seconds
- No equipment required"""
    },
    {
        "id": "burns-parkland-2026",
        "title": "Quemaduras: Regla del 9 y Parkland",
        "title_pt": "Queimaduras: Regra dos 9 e Parkland",
        "title_en": "Burns: Rule of 9s and Parkland",
        "description": "Estimación de superficie y resucitación",
        "description_pt": "Estimativa de superfície e ressuscitação",
        "description_en": "Surface estimation and resuscitation",
        "category": "trauma",
        "icon": "flame",
        "color": "#F97316",
        "is_premium_only": True,
        "content": """# Quemaduras 2026

## Regla del 9 (Adultos)
| Región | % SCQ |
|--------|-------|
| Cabeza | 9% |
| Cada brazo | 9% |
| Tórax anterior | 18% |
| Espalda | 18% |
| Cada pierna | 18% |
| Genitales | 1% |

## Regla del 9 Pediátrica
| Edad | Cabeza | Cada pierna |
|------|--------|-------------|
| <1 año | 18% | 14% |
| 1-4 años | 15% | 15% |
| 5-9 años | 13% | 16% |
| >10 años | 9% | 18% |

## Fórmula de Parkland

> **4ml x kg x %SCQ = Volumen en 24h**

### Distribución
- **Primera mitad**: en las primeras 8h (desde la quemadura)
- **Segunda mitad**: en las siguientes 16h

### Ejemplo
Paciente 70kg, 40% SCQ:
- 4 x 70 x 40 = 11,200ml en 24h
- Primeras 8h: 5,600ml (700ml/h)
- Siguientes 16h: 5,600ml (350ml/h)

## Criterios de Derivación a Unidad de Quemados
- >20% SCQ en adultos
- >10% SCQ en niños o ancianos
- Quemaduras faciales, manos, pies, genitales
- Quemaduras eléctricas o químicas
- Lesiones por inhalación
- Quemaduras circunferenciales""",
        "content_pt": """# Queimaduras 2026

## Regra dos 9 (Adultos)
| Região | % SCQ |
|--------|-------|
| Cabeça | 9% |
| Cada braço | 9% |
| Tórax anterior | 18% |
| Costas | 18% |
| Cada perna | 18% |
| Genitais | 1% |

## Fórmula de Parkland

> **4ml x kg x %SCQ = Volume em 24h**

### Distribuição
- **Primeira metade**: nas primeiras 8h (desde a queimadura)
- **Segunda metade**: nas 16h seguintes

## Critérios de Transferência para Unidade de Queimados
- >20% SCQ em adultos
- >10% SCQ em crianças ou idosos
- Queimaduras faciais, mãos, pés, genitais
- Queimaduras elétricas ou químicas
- Lesões inalatórias
- Queimaduras circunferenciais""",
        "content_en": """# Burns 2026

## Rule of 9s (Adults)
| Region | %TBSA |
|--------|-------|
| Head | 9% |
| Each arm | 9% |
| Anterior trunk | 18% |
| Back | 18% |
| Each leg | 18% |
| Genitals | 1% |

## Pediatric Rule of 9s
| Age | Head | Each leg |
|-----|------|----------|
| <1 year | 18% | 14% |
| 1-4 years | 15% | 15% |
| 5-9 years | 13% | 16% |
| >10 years | 9% | 18% |

## Parkland Formula

> **4ml x kg x %TBSA = Volume in 24h**

### Distribution
- **First half**: in the first 8h (from burn time)
- **Second half**: over next 16h

### Example
70kg patient, 40% TBSA:
- 4 x 70 x 40 = 11,200ml in 24h
- First 8h: 5,600ml (700ml/h)
- Next 16h: 5,600ml (350ml/h)

## Burn Unit Referral Criteria
- >20% TBSA in adults
- >10% TBSA in children or elderly
- Face, hands, feet, genital burns
- Electrical or chemical burns
- Inhalation injury
- Circumferential burns"""
    },
    {
        "id": "gcs-detailed-2026",
        "title": "Escala de Glasgow Detallada",
        "title_pt": "Escala de Glasgow Detalhada",
        "title_en": "Glasgow Coma Scale Detailed",
        "description": "GCS con trampas comunes y variantes",
        "description_pt": "GCS com armadilhas comuns e variantes",
        "description_en": "GCS with common pitfalls and variants",
        "category": "trauma",
        "icon": "fitness",
        "color": "#8B5CF6",
        "is_premium_only": False,
        "content": """# Escala de Glasgow (GCS) 2026

## Componentes

### Apertura Ocular (E)
| Puntos | Respuesta |
|--------|-----------|
| 4 | Espontánea |
| 3 | A la voz |
| 2 | Al dolor |
| 1 | Ninguna |

### Respuesta Verbal (V)
| Puntos | Respuesta |
|--------|-----------|
| 5 | Orientada |
| 4 | Confusa |
| 3 | Palabras inapropiadas |
| 2 | Sonidos incomprensibles |
| 1 | Ninguna |

### Respuesta Motora (M)
| Puntos | Respuesta |
|--------|-----------|
| 6 | Obedece órdenes |
| 5 | Localiza dolor |
| 4 | Retira al dolor |
| 3 | Flexión anormal (decorticación) |
| 2 | Extensión (descerebración) |
| 1 | Ninguna |

## ⚠️ Trampas Comunes
- **Intubado**: No puntuar V, anotar como "T" (ej: E3VTM5)
- **Edema palpebral**: No puntuar E, anotar como "C"
- **Parálisis/Sedación**: Documentar y no usar para decisiones
- **Asimetría**: Usar MEJOR respuesta

## Clasificación de TCE
| GCS | Gravedad |
|-----|----------|
| 14-15 | Leve |
| 9-13 | Moderado |
| 3-8 | Grave (IOT) |

## GCS Pupilar (GCS-P)
> GCS-P = GCS - Reactividad Pupilar
- Ambas reactivas: 0
- Una reactiva: -1
- Ninguna reactiva: -2""",
        "content_pt": """# Escala de Glasgow (GCS) 2026

## Componentes

### Abertura Ocular (O)
| Pontos | Resposta |
|--------|----------|
| 4 | Espontânea |
| 3 | À voz |
| 2 | À dor |
| 1 | Nenhuma |

### Resposta Verbal (V)
| Pontos | Resposta |
|--------|----------|
| 5 | Orientada |
| 4 | Confusa |
| 3 | Palavras inapropriadas |
| 2 | Sons incompreensíveis |
| 1 | Nenhuma |

### Resposta Motora (M)
| Pontos | Resposta |
|--------|----------|
| 6 | Obedece comandos |
| 5 | Localiza dor |
| 4 | Retira à dor |
| 3 | Flexão anormal (decorticação) |
| 2 | Extensão (descerebração) |
| 1 | Nenhuma |

## ⚠️ Armadilhas Comuns
- **Intubado**: Não pontuar V, anotar como "T"
- **Edema palpebral**: Não pontuar O, anotar como "C"
- **Paralisia/Sedação**: Documentar

## Classificação TCE
| GCS | Gravidade |
|-----|-----------|
| 14-15 | Leve |
| 9-13 | Moderado |
| 3-8 | Grave (IOT) |""",
        "content_en": """# Glasgow Coma Scale (GCS) 2026

## Components

### Eye Opening (E)
| Score | Response |
|-------|----------|
| 4 | Spontaneous |
| 3 | To voice |
| 2 | To pain |
| 1 | None |

### Verbal Response (V)
| Score | Response |
|-------|----------|
| 5 | Oriented |
| 4 | Confused |
| 3 | Inappropriate words |
| 2 | Incomprehensible sounds |
| 1 | None |

### Motor Response (M)
| Score | Response |
|-------|----------|
| 6 | Obeys commands |
| 5 | Localizes pain |
| 4 | Withdraws to pain |
| 3 | Abnormal flexion (decorticate) |
| 2 | Extension (decerebrate) |
| 1 | None |

## ⚠️ Common Pitfalls
- **Intubated**: Don't score V, note as "T" (e.g., E3VTM5)
- **Periorbital edema**: Don't score E, note as "C"
- **Paralysis/Sedation**: Document and don't use for decisions
- **Asymmetry**: Use BEST response

## TBI Classification
| GCS | Severity |
|-----|----------|
| 14-15 | Mild |
| 9-13 | Moderate |
| 3-8 | Severe (intubate) |

## Pupil GCS (GCS-P)
> GCS-P = GCS - Pupil Reactivity Score
- Both reactive: 0
- One reactive: -1
- Neither reactive: -2"""
    },
    
    # ===== PROCEDURES & NURSING SKILLS =====
    {
        "id": "chest-drain-2026",
        "title": "Drenaje Torácico (Pleur-evac)",
        "title_pt": "Dreno Torácico (Pleur-evac)",
        "title_en": "Chest Drain (Pleur-evac)",
        "description": "Cuidados del drenaje pleural",
        "description_pt": "Cuidados do dreno pleural",
        "description_en": "Pleural drain management",
        "category": "procedures",
        "icon": "bandage",
        "color": "#0EA5E9",
        "is_premium_only": True,
        "content": """# Drenaje Torácico 2026

[DIAGRAM_PLACEHOLDER: chest_drain_pleurevac.png]

## Componentes del Sistema
1. **Cámara de recolección**: Mide débito
2. **Sello de agua**: Burbujeo indica fuga aérea
3. **Cámara de succión**: Controla presión negativa

## Cuidados de Enfermería

### Monitorización
- Débito horario (primeras 24h)
- Características del líquido
- Burbujeo en sello de agua
- Oscilación (tidaling)

### Signos de Alarma
- **>200ml/h** = Hemorragia activa
- **Burbujeo continuo** = Fuga aérea persistente
- **Sin oscilación** = Obstrucción o re-expansión completa
- **Enfisema subcutáneo** progresivo

## Técnica de Ordeño
> ⚠️ **CONTROVERSIA 2026**: Ya no se recomienda rutinariamente
- Solo si obstrucción visible por coágulos
- Puede generar presión negativa excesiva

## Retiro del Drenaje
### Criterios
- Débito <150-200ml/24h (seroso)
- Sin fuga aérea en 24h
- Pulmón expandido en Rx

### Técnica
1. Maniobra de Valsalva o espiración
2. Retirada rápida
3. Oclusión inmediata con vaselina
4. Rx control post-retiro""",
        "content_pt": """# Dreno Torácico 2026

[DIAGRAM_PLACEHOLDER: chest_drain_pleurevac.png]

## Componentes do Sistema
1. **Câmara de coleta**: Mede débito
2. **Selo d'água**: Borbulhamento indica fístula aérea
3. **Câmara de sucção**: Controla pressão negativa

## Cuidados de Enfermagem

### Monitorização
- Débito horário (primeiras 24h)
- Características do líquido
- Borbulhamento no selo d'água
- Oscilação (tidaling)

### Sinais de Alarme
- **>200ml/h** = Sangramento ativo
- **Borbulhamento contínuo** = Fístula aérea persistente
- **Sem oscilação** = Obstrução ou re-expansão completa

## Retirada do Dreno
### Critérios
- Débito <150-200ml/24h (seroso)
- Sem fístula aérea em 24h
- Pulmão expandido no Rx

### Técnica
1. Manobra de Valsalva ou expiração
2. Retirada rápida
3. Oclusão imediata com vaselina
4. Rx controle pós-retirada""",
        "content_en": """# Chest Drain 2026

[DIAGRAM_PLACEHOLDER: chest_drain_pleurevac.png]

## System Components
1. **Collection chamber**: Measures output
2. **Water seal**: Bubbling indicates air leak
3. **Suction chamber**: Controls negative pressure

## Nursing Care

### Monitoring
- Hourly output (first 24h)
- Fluid characteristics
- Water seal bubbling
- Oscillation (tidaling)

### Warning Signs
- **>200ml/h** = Active hemorrhage
- **Continuous bubbling** = Persistent air leak
- **No oscillation** = Obstruction or complete re-expansion
- Progressive **subcutaneous emphysema**

## Milking Technique
> ⚠️ **2026 CONTROVERSY**: No longer routinely recommended
- Only if visible clot obstruction
- May generate excessive negative pressure

## Drain Removal
### Criteria
- Output <150-200ml/24h (serous)
- No air leak for 24h
- Lung expanded on CXR

### Technique
1. Valsalva maneuver or expiration
2. Rapid removal
3. Immediate petroleum gauze occlusion
4. Post-removal CXR"""
    },
    {
        "id": "medication-errors-2026",
        "title": "Errores de Medicación: 5 Correctos",
        "title_pt": "Erros de Medicação: 5 Certos",
        "title_en": "Medication Errors: 5 Rights",
        "description": "Los 5 correctos en la práctica real",
        "description_pt": "Os 5 certos na prática real",
        "description_en": "The 5 rights in real practice",
        "category": "procedures",
        "icon": "shield-checkmark",
        "color": "#10B981",
        "is_premium_only": False,
        "content": """# Errores de Medicación 2026

## Los 5 Correctos Clásicos
1. **Paciente correcto**: Verificar con 2 identificadores
2. **Medicamento correcto**: Leer etiqueta 3 veces
3. **Dosis correcta**: Calcular, verificar con colega si duda
4. **Vía correcta**: Confirmar compatibilidad
5. **Hora correcta**: Respetar intervalos

## Los 5 Correctos Extendidos (2026)
6. **Documentación correcta**: Registrar antes y después
7. **Razón correcta**: ¿Está indicado para este paciente?
8. **Respuesta correcta**: Monitorizar efectos
9. **Forma correcta**: Tableta, jarabe, IV compatible
10. **Caducidad correcta**: Verificar fecha

## Medicamentos de Alto Riesgo (High-Alert)

### APINCH
- **A**nticoagulantes
- **P**otasio y electrolitos IV
- **I**nsulina
- **N**arcóticos/Opioides
- **C**itotóxicos
- **H**eparina

### Doble Verificación Obligatoria
- Insulina
- Heparina
- Opioides IV
- Quimioterapia
- Potasio IV

## Errores Más Comunes
1. Confusión de nombres similares (LASA)
2. Cálculo incorrecto de dosis pediátricas
3. Velocidad de infusión incorrecta
4. Vía de administración equivocada
5. Omisión de alergias documentadas

> **REGLA DE ORO**: Si algo no parece correcto, DETENTE y verifica""",
        "content_pt": """# Erros de Medicação 2026

## Os 5 Certos Clássicos
1. **Paciente certo**: Verificar com 2 identificadores
2. **Medicamento certo**: Ler rótulo 3 vezes
3. **Dose certa**: Calcular, verificar com colega se dúvida
4. **Via certa**: Confirmar compatibilidade
5. **Hora certa**: Respeitar intervalos

## Os 5 Certos Estendidos (2026)
6. **Documentação certa**: Registrar antes e depois
7. **Razão certa**: Está indicado para este paciente?
8. **Resposta certa**: Monitorar efeitos
9. **Forma certa**: Comprimido, xarope, IV compatível
10. **Validade certa**: Verificar data

## Medicamentos de Alto Risco (High-Alert)

### APINCH
- **A**nticoagulantes
- **P**otássio e eletrólitos IV
- **I**nsulina
- **N**arcóticos/Opioides
- **C**itotóxicos
- **H**eparina

### Dupla Checagem Obrigatória
- Insulina
- Heparina
- Opioides IV
- Quimioterapia
- Potássio IV

> **REGRA DE OURO**: Se algo não parece certo, PARE e verifique""",
        "content_en": """# Medication Errors 2026

## The Classic 5 Rights
1. **Right patient**: Verify with 2 identifiers
2. **Right medication**: Read label 3 times
3. **Right dose**: Calculate, verify with colleague if doubt
4. **Right route**: Confirm compatibility
5. **Right time**: Respect intervals

## Extended 5 Rights (2026)
6. **Right documentation**: Record before and after
7. **Right reason**: Is it indicated for this patient?
8. **Right response**: Monitor effects
9. **Right form**: Tablet, syrup, IV compatible
10. **Right expiration**: Check date

## High-Alert Medications

### APINCH
- **A**nticoagulants
- **P**otassium and IV electrolytes
- **I**nsulin
- **N**arcotics/Opioids
- **C**ytotoxics
- **H**eparin

### Mandatory Double-Check
- Insulin
- Heparin
- IV Opioids
- Chemotherapy
- IV Potassium

## Most Common Errors
1. Look-alike/Sound-alike (LASA) confusion
2. Incorrect pediatric dose calculation
3. Wrong infusion rate
4. Wrong route of administration
5. Missed documented allergies

> **GOLDEN RULE**: If something doesn't seem right, STOP and verify"""
    },
    {
        "id": "copd-asthma-2026",
        "title": "EPOC vs Asma: Crisis",
        "title_pt": "DPOC vs Asma: Crise",
        "title_en": "COPD vs Asthma: Crisis",
        "description": "Diferencias en el manejo de exacerbaciones",
        "description_pt": "Diferenças no manejo das exacerbações",
        "description_en": "Differences in exacerbation management",
        "category": "respiratory",
        "icon": "cloud",
        "color": "#06B6D4",
        "is_premium_only": False,
        "content": """# EPOC vs Asma: Crisis 2026

## Diferencias Clínicas

| Característica | EPOC | Asma |
|----------------|------|------|
| Edad inicio | >40 años | Infancia/joven |
| Tabaquismo | Casi siempre | Variable |
| Reversibilidad | Parcial | Completa |
| Síntomas nocturnos | Raros | Frecuentes |
| Alergia | Rara | Común |

## Tratamiento Crisis

### Asma Aguda
1. **SABA**: Salbutamol 4-8 puffs cada 20min (1h)
2. **Corticoides sistémicos**: Prednisona 40-50mg VO o IV
3. **Ipratropio**: Si severa
4. **Magnesio**: 2g IV si severa
5. **Adrenalina IM**: Si anafilaxia asociada

### EPOC Exacerbada
1. **SABA + SAMA**: Salbutamol + Ipratropio
2. **Corticoides**: Prednisona 40mg x 5 días
3. **Antibióticos**: Si esputo purulento o gravedad
4. **VNI**: Si pH <7.35 y pCO2 >45
5. **Oxígeno**: Objetivo SatO2 88-92%

## ⚠️ Diferencia Clave en O2
- **Asma**: O2 alto flujo seguro
- **EPOC**: O2 titulado (riesgo hipercapnia)

## Criterios de Gravedad - Asma
- No puede completar frases
- FC >120, FR >30
- Silencio auscultatorio
- PEF <50% predicho
- SatO2 <92%""",
        "content_pt": """# DPOC vs Asma: Crise 2026

## Diferenças Clínicas

| Característica | DPOC | Asma |
|----------------|------|------|
| Idade início | >40 anos | Infância/jovem |
| Tabagismo | Quase sempre | Variável |
| Reversibilidade | Parcial | Completa |
| Sintomas noturnos | Raros | Frequentes |
| Alergia | Rara | Comum |

## Tratamento Crise

### Asma Aguda
1. **SABA**: Salbutamol 4-8 puffs cada 20min (1h)
2. **Corticoides sistêmicos**: Prednisona 40-50mg VO ou IV
3. **Ipratrópio**: Se severa
4. **Magnésio**: 2g IV se severa

### DPOC Exacerbada
1. **SABA + SAMA**: Salbutamol + Ipratrópio
2. **Corticoides**: Prednisona 40mg x 5 dias
3. **Antibióticos**: Se escarro purulento ou gravidade
4. **VNI**: Se pH <7.35 e pCO2 >45
5. **Oxigênio**: Objetivo SatO2 88-92%

## ⚠️ Diferença Chave em O2
- **Asma**: O2 alto fluxo seguro
- **DPOC**: O2 titulado (risco hipercapnia)""",
        "content_en": """# COPD vs Asthma: Crisis 2026

## Clinical Differences

| Feature | COPD | Asthma |
|---------|------|--------|
| Age onset | >40 years | Childhood/young |
| Smoking | Almost always | Variable |
| Reversibility | Partial | Complete |
| Nocturnal symptoms | Rare | Frequent |
| Allergy | Rare | Common |

## Crisis Treatment

### Acute Asthma
1. **SABA**: Albuterol 4-8 puffs every 20min (1h)
2. **Systemic corticosteroids**: Prednisone 40-50mg PO or IV
3. **Ipratropium**: If severe
4. **Magnesium**: 2g IV if severe
5. **IM Epinephrine**: If associated anaphylaxis

### COPD Exacerbation
1. **SABA + SAMA**: Albuterol + Ipratropium
2. **Corticosteroids**: Prednisone 40mg x 5 days
3. **Antibiotics**: If purulent sputum or severity
4. **NIV**: If pH <7.35 and pCO2 >45
5. **Oxygen**: Target SpO2 88-92%

## ⚠️ Key Difference in O2
- **Asthma**: High-flow O2 safe
- **COPD**: Titrated O2 (hypercapnia risk)

## Severity Criteria - Asthma
- Cannot complete sentences
- HR >120, RR >30
- Silent chest
- PEF <50% predicted
- SpO2 <92%"""
    },
]

# ========================
# AUTH ENDPOINTS
# ========================

@api_router.post("/auth/register", response_model=TokenResponse)
async def register(user: UserCreate):
    existing = await db.users.find_one({"email": user.email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    user_id = str(uuid.uuid4())
    user_doc = {
        "id": user_id,
        "email": user.email,
        "password_hash": hash_password(user.password),
        "name": user.name,
        "language": user.language,
        "is_premium": False,
        "created_at": datetime.utcnow(),
        "completed_protocols": [],
        "test_scores": {}
    }
    
    await db.users.insert_one(user_doc)
    token = create_access_token(user_id)
    
    return TokenResponse(
        access_token=token,
        user=UserResponse(
            id=user_id,
            email=user.email,
            name=user.name,
            language=user.language,
            is_premium=False,
            created_at=user_doc["created_at"],
            completed_protocols=[],
            test_scores={}
        )
    )

@api_router.post("/auth/login", response_model=TokenResponse)
async def login(credentials: UserLogin):
    user = await db.users.find_one({"email": credentials.email})
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    if not verify_password(credentials.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    token = create_access_token(user["id"])
    
    return TokenResponse(
        access_token=token,
        user=UserResponse(
            id=user["id"],
            email=user["email"],
            name=user["name"],
            language=user.get("language", "es"),
            is_premium=user.get("is_premium", False),
            created_at=user["created_at"],
            completed_protocols=user.get("completed_protocols", []),
            test_scores=user.get("test_scores", {})
        )
    )

@api_router.get("/auth/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    return UserResponse(
        id=current_user["id"],
        email=current_user["email"],
        name=current_user["name"],
        language=current_user.get("language", "es"),
        is_premium=current_user.get("is_premium", False),
        created_at=current_user["created_at"],
        completed_protocols=current_user.get("completed_protocols", []),
        test_scores=current_user.get("test_scores", {})
    )

# ========================
# PROTOCOLS ENDPOINTS
# ========================

@api_router.get("/protocols", response_model=List[ProtocolResponse])
async def get_protocols():
    return [ProtocolResponse(**p) for p in MEDICAL_PROTOCOLS]

@api_router.get("/protocols/{protocol_id}", response_model=ProtocolResponse)
async def get_protocol(protocol_id: str, current_user: dict = Depends(get_current_user)):
    protocol = next((p for p in MEDICAL_PROTOCOLS if p["id"] == protocol_id), None)
    if not protocol:
        raise HTTPException(status_code=404, detail="Protocol not found")
    
    if protocol["is_premium_only"] and not current_user.get("is_premium", False):
        raise HTTPException(status_code=403, detail="Premium subscription required")
    
    return ProtocolResponse(**protocol)

@api_router.post("/protocols/{protocol_id}/complete")
async def mark_protocol_complete(protocol_id: str, current_user: dict = Depends(get_current_user)):
    protocol = next((p for p in MEDICAL_PROTOCOLS if p["id"] == protocol_id), None)
    if not protocol:
        raise HTTPException(status_code=404, detail="Protocol not found")
    
    completed = current_user.get("completed_protocols", [])
    if protocol_id not in completed:
        completed.append(protocol_id)
        await db.users.update_one(
            {"id": current_user["id"]},
            {"$set": {"completed_protocols": completed}}
        )
    
    return {"message": "Protocol marked as complete", "completed_protocols": completed}

# ========================
# MEDICATIONS ENDPOINTS
# ========================

@api_router.get("/medications", response_model=List[MedicationResponse])
async def get_medications(search: Optional[str] = None, category: Optional[str] = None):
    results = MEDICATIONS
    
    if search:
        search_lower = search.lower()
        results = [m for m in results if search_lower in m["name"].lower() or search_lower in m["category"].lower()]
    
    if category:
        results = [m for m in results if m["category"].lower() == category.lower()]
    
    return [MedicationResponse(**m) for m in results]

@api_router.get("/medications/categories")
async def get_medication_categories():
    categories = list(set(m["category"] for m in MEDICATIONS))
    return {"categories": sorted(categories)}

# ========================
# CALCULATORS ENDPOINTS
# ========================

@api_router.post("/calculators/gasometry", response_model=GasometryResult)
async def calculate_gasometry(data: GasometryInput):
    # Anion Gap calculation
    anion_gap = data.na - (data.cl + data.hco3)
    
    if anion_gap <= 12:
        ag_interpretation = "Normal (8-12 mEq/L)"
    else:
        ag_interpretation = f"Elevated ({anion_gap:.1f} mEq/L) - Consider MUDPILES causes"
    
    # Winter's Formula for metabolic acidosis compensation
    expected_pco2 = (1.5 * data.hco3) + 8
    expected_pco2_min = expected_pco2 - 2
    expected_pco2_max = expected_pco2 + 2
    
    has_respiratory_acidosis = data.pco2 > expected_pco2_max
    
    if data.pco2 > expected_pco2_max:
        winters_interpretation = "⚠️ Concomitant Respiratory Acidosis (Risk of Respiratory Failure)"
    elif data.pco2 < expected_pco2_min:
        winters_interpretation = "Concomitant Respiratory Alkalosis"
    else:
        winters_interpretation = "Appropriate respiratory compensation"
    
    return GasometryResult(
        anion_gap=round(anion_gap, 1),
        anion_gap_interpretation=ag_interpretation,
        expected_pco2_min=round(expected_pco2_min, 1),
        expected_pco2_max=round(expected_pco2_max, 1),
        measured_pco2=data.pco2,
        winters_interpretation=winters_interpretation,
        has_respiratory_acidosis=has_respiratory_acidosis
    )

# ========================
# AI QUIZ ENDPOINTS
# ========================

@api_router.post("/quiz/generate", response_model=QuizGenerateResponse)
async def generate_quiz(request: QuizGenerateRequest, current_user: dict = Depends(get_current_user)):
    protocol = next((p for p in MEDICAL_PROTOCOLS if p["id"] == request.protocol_id), None)
    if not protocol:
        raise HTTPException(status_code=404, detail="Protocol not found")
    
    if protocol["is_premium_only"] and not current_user.get("is_premium", False):
        raise HTTPException(status_code=403, detail="Premium subscription required")
    
    # Get content based on language
    if request.language == "pt":
        content = protocol["content_pt"]
        title = protocol["title_pt"]
    elif request.language == "en":
        content = protocol["content_en"]
        title = protocol["title_en"]
    else:
        content = protocol["content"]
        title = protocol["title"]
    
    try:
        chat = LlmChat(
            api_key=EMERGENT_LLM_KEY,
            session_id=f"quiz-{current_user['id']}-{request.protocol_id}",
            system_message="""You are a medical education expert. Generate multiple choice quiz questions based on the provided medical protocol content. 
            
Rules:
- Questions must be clinically relevant and test understanding
- Each question must have exactly 4 options (A, B, C, D)
- Only ONE option should be correct
- Output ONLY valid JSON, no markdown

Output format (JSON array):
[
  {
    "question": "Question text?",
    "options": ["Option A", "Option B", "Option C", "Option D"],
    "correct_index": 0
  }
]"""
        ).with_model("openai", "gpt-4.1")
        
        lang_map = {"es": "Spanish", "pt": "Portuguese (Brazilian)", "en": "English"}
        lang_instruction = f"Generate questions in {lang_map.get(request.language, 'Spanish')}."
        
        prompt = f"""{lang_instruction}

Generate {request.num_questions} multiple choice questions about this medical protocol:

Title: {title}

Content:
{content}

Output ONLY the JSON array."""
        
        response = await chat.send_message(UserMessage(text=prompt))
        
        response_text = response.strip()
        if response_text.startswith("```"):
            lines = response_text.split("\n")
            response_text = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
        
        questions_data = json.loads(response_text)
        
        quiz_id = str(uuid.uuid4())
        questions = []
        for i, q in enumerate(questions_data):
            questions.append({
                "id": f"q{i+1}",
                "question": q["question"],
                "options": q["options"],
                "correct_index": q["correct_index"]
            })
        
        quiz_doc = {
            "id": quiz_id,
            "protocol_id": request.protocol_id,
            "user_id": current_user["id"],
            "questions": questions,
            "created_at": datetime.utcnow(),
            "language": request.language
        }
        
        await db.quizzes.insert_one(quiz_doc)
        
        safe_questions = [{
            "id": q["id"],
            "question": q["question"],
            "options": q["options"]
        } for q in questions]
        
        return QuizGenerateResponse(
            quiz_id=quiz_id,
            protocol_id=request.protocol_id,
            questions=safe_questions
        )
        
    except Exception as e:
        logger.error(f"Error generating quiz: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error generating quiz: {str(e)}")

@api_router.post("/quiz/evaluate", response_model=QuizEvaluateResponse)
async def evaluate_quiz(request: QuizEvaluateRequest, current_user: dict = Depends(get_current_user)):
    quiz = await db.quizzes.find_one({"id": request.quiz_id, "user_id": current_user["id"]})
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    
    results = []
    correct_count = 0
    
    for answer in request.answers:
        question = next((q for q in quiz["questions"] if q["id"] == answer.question_id), None)
        if question:
            is_correct = answer.selected_index == question["correct_index"]
            if is_correct:
                correct_count += 1
            results.append({
                "question_id": answer.question_id,
                "question": question["question"],
                "selected_index": answer.selected_index,
                "correct_index": question["correct_index"],
                "is_correct": is_correct,
                "options": question["options"]
            })
    
    total = len(quiz["questions"])
    score = int((correct_count / total) * 100) if total > 0 else 0
    passed = score >= 70
    
    test_scores = current_user.get("test_scores", {})
    test_scores[quiz["protocol_id"]] = max(test_scores.get(quiz["protocol_id"], 0), score)
    
    await db.users.update_one(
        {"id": current_user["id"]},
        {"$set": {"test_scores": test_scores}}
    )
    
    return QuizEvaluateResponse(
        quiz_id=request.quiz_id,
        total_questions=total,
        correct_answers=correct_count,
        score_percentage=score,
        passed=passed,
        results=results
    )

# ========================
# SUBSCRIPTION ENDPOINTS
# ========================

@api_router.post("/subscription/update")
async def update_subscription(update: SubscriptionUpdate, current_user: dict = Depends(get_current_user)):
    if update.action == "upgrade":
        await db.users.update_one(
            {"id": current_user["id"]},
            {"$set": {"is_premium": True}}
        )
        return {"message": "Successfully upgraded to Premium!", "is_premium": True}
    elif update.action == "downgrade":
        await db.users.update_one(
            {"id": current_user["id"]},
            {"$set": {"is_premium": False}}
        )
        return {"message": "Subscription cancelled", "is_premium": False}
    else:
        raise HTTPException(status_code=400, detail="Invalid action")

# ========================
# UTILITY ENDPOINTS
# ========================

@api_router.get("/")
async def root():
    return {"message": "UP! Medical Protocols API v2.0", "version": "2026 Global Edition", "protocols": len(MEDICAL_PROTOCOLS), "medications": len(MEDICATIONS)}

@api_router.get("/health")
async def health():
    return {"status": "healthy"}

# Include the router
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
