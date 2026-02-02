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

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

JWT_SECRET = os.environ.get('JWT_SECRET', 'default_secret_key')
JWT_ALGORITHM = os.environ.get('JWT_ALGORITHM', 'HS256')
JWT_EXPIRATION_HOURS = 24 * 7

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY')
security = HTTPBearer()

app = FastAPI(title="UP! Medical Protocols API v2.0")
api_router = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ========================
# MODELS
# ========================

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    name: str
    language: str = "es"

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
    action: str

# ========================
# AUTH HELPERS
# ========================

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(user_id: str) -> str:
    expire = datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS)
    payload = {"sub": user_id, "exp": expire, "iat": datetime.utcnow()}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def decode_access_token(token: str) -> Optional[str]:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload.get("sub")
    except:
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
# LOAD DATA FROM JSON FILES
# ========================

def load_protocols():
    try:
        with open(ROOT_DIR / 'data' / 'protocols.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    except:
        return []

def load_medications():
    try:
        with open(ROOT_DIR / 'data' / 'medications.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    except:
        return []

MEDICAL_PROTOCOLS = load_protocols()
MEDICATIONS = load_medications()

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
            id=user_id, email=user.email, name=user.name, language=user.language,
            is_premium=False, created_at=user_doc["created_at"],
            completed_protocols=[], test_scores={}
        )
    )

@api_router.post("/auth/login", response_model=TokenResponse)
async def login(credentials: UserLogin):
    user = await db.users.find_one({"email": credentials.email})
    if not user or not verify_password(credentials.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    token = create_access_token(user["id"])
    return TokenResponse(
        access_token=token,
        user=UserResponse(
            id=user["id"], email=user["email"], name=user["name"],
            language=user.get("language", "es"), is_premium=user.get("is_premium", False),
            created_at=user["created_at"], completed_protocols=user.get("completed_protocols", []),
            test_scores=user.get("test_scores", {})
        )
    )

@api_router.get("/auth/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    return UserResponse(
        id=current_user["id"], email=current_user["email"], name=current_user["name"],
        language=current_user.get("language", "es"), is_premium=current_user.get("is_premium", False),
        created_at=current_user["created_at"], completed_protocols=current_user.get("completed_protocols", []),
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
        await db.users.update_one({"id": current_user["id"]}, {"$set": {"completed_protocols": completed}})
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
    anion_gap = data.na - (data.cl + data.hco3)
    ag_interpretation = "Normal (8-12 mEq/L)" if anion_gap <= 12 else f"Elevated ({anion_gap:.1f} mEq/L) - Consider MUDPILES causes"
    
    expected_pco2 = (1.5 * data.hco3) + 8
    expected_pco2_min = expected_pco2 - 2
    expected_pco2_max = expected_pco2 + 2
    
    has_respiratory_acidosis = data.pco2 > expected_pco2_max
    
    if data.pco2 > expected_pco2_max:
        winters_interpretation = "Concomitant Respiratory Acidosis (Risk of Respiratory Failure)"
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
    
    content_key = f"content_{request.language}" if request.language in ["pt", "en"] else "content"
    title_key = f"title_{request.language}" if request.language in ["pt", "en"] else "title"
    content = protocol.get(content_key, protocol["content"])
    title = protocol.get(title_key, protocol["title"])
    
    try:
        chat = LlmChat(
            api_key=EMERGENT_LLM_KEY,
            session_id=f"quiz-{current_user['id']}-{request.protocol_id}",
            system_message="You are a medical education expert. Generate multiple choice quiz questions. Output ONLY valid JSON array with objects having: question, options (4 strings), correct_index (0-3)."
        ).with_model("openai", "gpt-4.1")
        
        lang_map = {"es": "Spanish", "pt": "Portuguese", "en": "English"}
        prompt = f"Generate {request.num_questions} multiple choice questions in {lang_map.get(request.language, 'Spanish')} about: {title}\n\nContent:\n{content[:2000]}\n\nOutput ONLY JSON array."
        
        response = await chat.send_message(UserMessage(text=prompt))
        response_text = response.strip()
        if response_text.startswith("```"):
            lines = response_text.split("\n")
            response_text = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
        
        questions_data = json.loads(response_text)
        quiz_id = str(uuid.uuid4())
        questions = [{"id": f"q{i+1}", **q} for i, q in enumerate(questions_data)]
        
        await db.quizzes.insert_one({
            "id": quiz_id, "protocol_id": request.protocol_id, "user_id": current_user["id"],
            "questions": questions, "created_at": datetime.utcnow(), "language": request.language
        })
        
        safe_questions = [{"id": q["id"], "question": q["question"], "options": q["options"]} for q in questions]
        return QuizGenerateResponse(quiz_id=quiz_id, protocol_id=request.protocol_id, questions=safe_questions)
    except Exception as e:
        logger.error(f"Error generating quiz: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error generating quiz: {str(e)}")

@api_router.post("/quiz/evaluate", response_model=QuizEvaluateResponse)
async def evaluate_quiz(request: QuizEvaluateRequest, current_user: dict = Depends(get_current_user)):
    quiz = await db.quizzes.find_one({"id": request.quiz_id, "user_id": current_user["id"]})
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")
    
    results, correct_count = [], 0
    for answer in request.answers:
        question = next((q for q in quiz["questions"] if q["id"] == answer.question_id), None)
        if question:
            is_correct = answer.selected_index == question["correct_index"]
            if is_correct: correct_count += 1
            results.append({
                "question_id": answer.question_id, "question": question["question"],
                "selected_index": answer.selected_index, "correct_index": question["correct_index"],
                "is_correct": is_correct, "options": question["options"]
            })
    
    total = len(quiz["questions"])
    score = int((correct_count / total) * 100) if total > 0 else 0
    
    test_scores = current_user.get("test_scores", {})
    test_scores[quiz["protocol_id"]] = max(test_scores.get(quiz["protocol_id"], 0), score)
    await db.users.update_one({"id": current_user["id"]}, {"$set": {"test_scores": test_scores}})
    
    return QuizEvaluateResponse(
        quiz_id=request.quiz_id, total_questions=total, correct_answers=correct_count,
        score_percentage=score, passed=score >= 70, results=results
    )

# ========================
# SUBSCRIPTION ENDPOINTS
# ========================

@api_router.post("/subscription/update")
async def update_subscription(update: SubscriptionUpdate, current_user: dict = Depends(get_current_user)):
    if update.action == "upgrade":
        await db.users.update_one({"id": current_user["id"]}, {"$set": {"is_premium": True}})
        return {"message": "Successfully upgraded to Premium!", "is_premium": True}
    elif update.action == "downgrade":
        await db.users.update_one({"id": current_user["id"]}, {"$set": {"is_premium": False}})
        return {"message": "Subscription cancelled", "is_premium": False}
    raise HTTPException(status_code=400, detail="Invalid action")

@api_router.get("/")
async def root():
    return {"message": "UP! Medical Protocols API v2.0", "version": "2026 Global Edition", "protocols": len(MEDICAL_PROTOCOLS), "medications": len(MEDICATIONS)}

@api_router.get("/health")
async def health():
    return {"status": "healthy"}

app.include_router(api_router)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
