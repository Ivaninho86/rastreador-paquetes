#!/usr/bin/env python3
"""
UP! Medical Protocols Backend API Test Suite
Tests all backend endpoints according to the review request
"""

import requests
import json
import uuid
import time
from datetime import datetime

# Configuration
BASE_URL = "https://onboarding-lang.preview.emergentagent.com/api"
TIMEOUT = 30

class BackendTester:
    def __init__(self):
        self.session = requests.Session()
        self.session.timeout = TIMEOUT
        self.user_token = None
        self.user_email = None
        self.test_results = []
        
    def log_test(self, test_name, success, message, details=None):
        """Log test results"""
        result = {
            "test": test_name,
            "success": success,
            "message": message,
            "timestamp": datetime.now().isoformat(),
            "details": details or {}
        }
        self.test_results.append(result)
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status}: {test_name} - {message}")
        if details and not success:
            print(f"   Details: {details}")
    
    def test_auth_register(self):
        """Test user registration"""
        try:
            # Generate unique email to avoid conflicts
            unique_id = str(uuid.uuid4())[:8]
            self.user_email = f"test.user.{unique_id}@upmedical.com"
            
            payload = {
                "email": self.user_email,
                "password": "SecurePass123!",
                "name": "Dr. Test User",
                "language": "es"
            }
            
            response = self.session.post(f"{BASE_URL}/auth/register", json=payload)
            
            if response.status_code == 200:
                data = response.json()
                if "access_token" in data and "user" in data:
                    self.user_token = data["access_token"]
                    user = data["user"]
                    
                    # Verify user data
                    expected_fields = ["id", "email", "name", "language", "is_premium", "created_at"]
                    missing_fields = [f for f in expected_fields if f not in user]
                    
                    if missing_fields:
                        self.log_test("Auth Register", False, f"Missing user fields: {missing_fields}")
                        return False
                    
                    if user["email"] != self.user_email:
                        self.log_test("Auth Register", False, f"Email mismatch: expected {self.user_email}, got {user['email']}")
                        return False
                    
                    if user["is_premium"] != False:
                        self.log_test("Auth Register", False, f"New user should not be premium: {user['is_premium']}")
                        return False
                    
                    self.log_test("Auth Register", True, f"User registered successfully: {user['email']}")
                    return True
                else:
                    self.log_test("Auth Register", False, "Missing access_token or user in response", response.json())
                    return False
            else:
                self.log_test("Auth Register", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Auth Register", False, f"Exception: {str(e)}")
            return False
    
    def test_auth_login(self):
        """Test user login"""
        try:
            if not self.user_email:
                self.log_test("Auth Login", False, "No user email available (register test failed)")
                return False
            
            payload = {
                "email": self.user_email,
                "password": "SecurePass123!"
            }
            
            response = self.session.post(f"{BASE_URL}/auth/login", json=payload)
            
            if response.status_code == 200:
                data = response.json()
                if "access_token" in data and "user" in data:
                    # Update token (should be same as register, but good to verify)
                    new_token = data["access_token"]
                    user = data["user"]
                    
                    if user["email"] != self.user_email:
                        self.log_test("Auth Login", False, f"Email mismatch in login response")
                        return False
                    
                    self.log_test("Auth Login", True, f"Login successful for: {user['email']}")
                    return True
                else:
                    self.log_test("Auth Login", False, "Missing access_token or user in response", response.json())
                    return False
            else:
                self.log_test("Auth Login", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Auth Login", False, f"Exception: {str(e)}")
            return False
    
    def test_auth_profile(self):
        """Test get user profile with JWT token"""
        try:
            if not self.user_token:
                self.log_test("Auth Profile", False, "No user token available")
                return False
            
            headers = {"Authorization": f"Bearer {self.user_token}"}
            response = self.session.get(f"{BASE_URL}/auth/me", headers=headers)
            
            if response.status_code == 200:
                user = response.json()
                
                if user["email"] != self.user_email:
                    self.log_test("Auth Profile", False, f"Email mismatch in profile")
                    return False
                
                self.log_test("Auth Profile", True, f"Profile retrieved for: {user['email']}")
                return True
            else:
                self.log_test("Auth Profile", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Auth Profile", False, f"Exception: {str(e)}")
            return False
    
    def test_get_protocols_list(self):
        """Test GET /api/protocols - should return 8 protocols"""
        try:
            response = self.session.get(f"{BASE_URL}/protocols")
            
            if response.status_code == 200:
                protocols = response.json()
                
                if not isinstance(protocols, list):
                    self.log_test("Get Protocols List", False, "Response is not a list")
                    return False
                
                if len(protocols) != 8:
                    self.log_test("Get Protocols List", False, f"Expected 8 protocols, got {len(protocols)}")
                    return False
                
                # Verify protocol structure
                required_fields = ["id", "title", "title_pt", "description", "description_pt", 
                                 "category", "is_premium_only", "icon", "color"]
                
                for i, protocol in enumerate(protocols):
                    missing_fields = [f for f in required_fields if f not in protocol]
                    if missing_fields:
                        self.log_test("Get Protocols List", False, f"Protocol {i} missing fields: {missing_fields}")
                        return False
                
                self.log_test("Get Protocols List", True, f"Retrieved {len(protocols)} protocols successfully")
                return True
            else:
                self.log_test("Get Protocols List", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Get Protocols List", False, f"Exception: {str(e)}")
            return False
    
    def test_get_free_protocol(self):
        """Test GET /api/protocols/{id} with free protocol (bls-acls-2026)"""
        try:
            if not self.user_token:
                self.log_test("Get Free Protocol", False, "No user token available")
                return False
            
            headers = {"Authorization": f"Bearer {self.user_token}"}
            protocol_id = "bls-acls-2026"
            
            response = self.session.get(f"{BASE_URL}/protocols/{protocol_id}", headers=headers)
            
            if response.status_code == 200:
                protocol = response.json()
                
                if protocol["id"] != protocol_id:
                    self.log_test("Get Free Protocol", False, f"Protocol ID mismatch")
                    return False
                
                if protocol["is_premium_only"] != False:
                    self.log_test("Get Free Protocol", False, f"BLS/ACLS should be free protocol")
                    return False
                
                # Should have content
                if not protocol.get("content") or not protocol.get("content_pt"):
                    self.log_test("Get Free Protocol", False, "Missing content fields")
                    return False
                
                self.log_test("Get Free Protocol", True, f"Free protocol accessed: {protocol['title']}")
                return True
            else:
                self.log_test("Get Free Protocol", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Get Free Protocol", False, f"Exception: {str(e)}")
            return False
    
    def test_get_premium_protocol_blocked(self):
        """Test GET /api/protocols/{id} with premium protocol (sepsis-2026) - should fail for free user"""
        try:
            if not self.user_token:
                self.log_test("Get Premium Protocol (Blocked)", False, "No user token available")
                return False
            
            headers = {"Authorization": f"Bearer {self.user_token}"}
            protocol_id = "sepsis-2026"
            
            response = self.session.get(f"{BASE_URL}/protocols/{protocol_id}", headers=headers)
            
            if response.status_code == 403:
                # This is expected - free user should be blocked from premium content
                self.log_test("Get Premium Protocol (Blocked)", True, "Premium protocol correctly blocked for free user")
                return True
            elif response.status_code == 200:
                self.log_test("Get Premium Protocol (Blocked)", False, "Premium protocol should be blocked for free user")
                return False
            else:
                self.log_test("Get Premium Protocol (Blocked)", False, f"Unexpected HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Get Premium Protocol (Blocked)", False, f"Exception: {str(e)}")
            return False
    
    def test_subscription_upgrade(self):
        """Test POST /api/subscription/update with upgrade action (MOCKED)"""
        try:
            if not self.user_token:
                self.log_test("Subscription Upgrade", False, "No user token available")
                return False
            
            headers = {"Authorization": f"Bearer {self.user_token}"}
            payload = {"action": "upgrade"}
            
            response = self.session.post(f"{BASE_URL}/subscription/update", json=payload, headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                
                if data.get("is_premium") != True:
                    self.log_test("Subscription Upgrade", False, "User should be premium after upgrade")
                    return False
                
                self.log_test("Subscription Upgrade", True, "MOCKED subscription upgrade successful")
                return True
            else:
                self.log_test("Subscription Upgrade", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Subscription Upgrade", False, f"Exception: {str(e)}")
            return False
    
    def test_get_premium_protocol_allowed(self):
        """Test GET /api/protocols/{id} with premium protocol after upgrade - should work"""
        try:
            if not self.user_token:
                self.log_test("Get Premium Protocol (Allowed)", False, "No user token available")
                return False
            
            headers = {"Authorization": f"Bearer {self.user_token}"}
            protocol_id = "sepsis-2026"
            
            response = self.session.get(f"{BASE_URL}/protocols/{protocol_id}", headers=headers)
            
            if response.status_code == 200:
                protocol = response.json()
                
                if protocol["id"] != protocol_id:
                    self.log_test("Get Premium Protocol (Allowed)", False, f"Protocol ID mismatch")
                    return False
                
                if protocol["is_premium_only"] != True:
                    self.log_test("Get Premium Protocol (Allowed)", False, f"Sepsis should be premium protocol")
                    return False
                
                # Should have content
                if not protocol.get("content") or not protocol.get("content_pt"):
                    self.log_test("Get Premium Protocol (Allowed)", False, "Missing content fields")
                    return False
                
                self.log_test("Get Premium Protocol (Allowed)", True, f"Premium protocol accessed after upgrade: {protocol['title']}")
                return True
            else:
                self.log_test("Get Premium Protocol (Allowed)", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Get Premium Protocol (Allowed)", False, f"Exception: {str(e)}")
            return False
    
    def test_quiz_generate(self):
        """Test POST /api/quiz/generate - generate quiz for a protocol"""
        try:
            if not self.user_token:
                self.log_test("Quiz Generate", False, "No user token available")
                return False
            
            headers = {"Authorization": f"Bearer {self.user_token}"}
            payload = {
                "protocol_id": "bls-acls-2026",
                "num_questions": 3,  # Use 3 questions to speed up
                "language": "es"
            }
            
            response = self.session.post(f"{BASE_URL}/quiz/generate", json=payload, headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                
                required_fields = ["quiz_id", "protocol_id", "questions"]
                missing_fields = [f for f in required_fields if f not in data]
                if missing_fields:
                    self.log_test("Quiz Generate", False, f"Missing fields: {missing_fields}")
                    return False
                
                if data["protocol_id"] != payload["protocol_id"]:
                    self.log_test("Quiz Generate", False, "Protocol ID mismatch")
                    return False
                
                questions = data["questions"]
                if len(questions) != 3:
                    self.log_test("Quiz Generate", False, f"Expected 3 questions, got {len(questions)}")
                    return False
                
                # Verify question structure
                for i, q in enumerate(questions):
                    required_q_fields = ["id", "question", "options"]
                    missing_q_fields = [f for f in required_q_fields if f not in q]
                    if missing_q_fields:
                        self.log_test("Quiz Generate", False, f"Question {i} missing fields: {missing_q_fields}")
                        return False
                    
                    if len(q["options"]) != 4:
                        self.log_test("Quiz Generate", False, f"Question {i} should have 4 options, got {len(q['options'])}")
                        return False
                    
                    # Should NOT contain correct_index (security)
                    if "correct_index" in q:
                        self.log_test("Quiz Generate", False, f"Question {i} should not expose correct_index")
                        return False
                
                # Store quiz_id for evaluation test
                self.quiz_id = data["quiz_id"]
                self.quiz_questions = questions
                
                self.log_test("Quiz Generate", True, f"Quiz generated with {len(questions)} questions")
                return True
            else:
                self.log_test("Quiz Generate", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Quiz Generate", False, f"Exception: {str(e)}")
            return False
    
    def test_quiz_evaluate(self):
        """Test POST /api/quiz/evaluate - submit answers and verify scoring"""
        try:
            if not self.user_token:
                self.log_test("Quiz Evaluate", False, "No user token available")
                return False
            
            if not hasattr(self, 'quiz_id') or not hasattr(self, 'quiz_questions'):
                self.log_test("Quiz Evaluate", False, "No quiz available (generate test failed)")
                return False
            
            headers = {"Authorization": f"Bearer {self.user_token}"}
            
            # Submit answers (mix of correct and incorrect to test scoring)
            answers = []
            for i, question in enumerate(self.quiz_questions):
                answers.append({
                    "question_id": question["id"],
                    "selected_index": i % 4  # This will give us a mix of answers
                })
            
            payload = {
                "quiz_id": self.quiz_id,
                "answers": answers
            }
            
            response = self.session.post(f"{BASE_URL}/quiz/evaluate", json=payload, headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                
                required_fields = ["quiz_id", "total_questions", "correct_answers", 
                                 "score_percentage", "passed", "results"]
                missing_fields = [f for f in required_fields if f not in data]
                if missing_fields:
                    self.log_test("Quiz Evaluate", False, f"Missing fields: {missing_fields}")
                    return False
                
                if data["quiz_id"] != self.quiz_id:
                    self.log_test("Quiz Evaluate", False, "Quiz ID mismatch")
                    return False
                
                if data["total_questions"] != 3:
                    self.log_test("Quiz Evaluate", False, f"Expected 3 total questions, got {data['total_questions']}")
                    return False
                
                # Verify results structure
                results = data["results"]
                if len(results) != 3:
                    self.log_test("Quiz Evaluate", False, f"Expected 3 results, got {len(results)}")
                    return False
                
                for i, result in enumerate(results):
                    required_r_fields = ["question_id", "question", "selected_index", 
                                       "correct_index", "is_correct", "options"]
                    missing_r_fields = [f for f in required_r_fields if f not in result]
                    if missing_r_fields:
                        self.log_test("Quiz Evaluate", False, f"Result {i} missing fields: {missing_r_fields}")
                        return False
                
                # Verify score calculation
                correct_count = sum(1 for r in results if r["is_correct"])
                expected_score = int((correct_count / 3) * 100)
                
                if data["correct_answers"] != correct_count:
                    self.log_test("Quiz Evaluate", False, f"Correct answers mismatch: expected {correct_count}, got {data['correct_answers']}")
                    return False
                
                if data["score_percentage"] != expected_score:
                    self.log_test("Quiz Evaluate", False, f"Score calculation error: expected {expected_score}%, got {data['score_percentage']}%")
                    return False
                
                expected_passed = expected_score >= 70
                if data["passed"] != expected_passed:
                    self.log_test("Quiz Evaluate", False, f"Pass/fail logic error: expected {expected_passed}, got {data['passed']}")
                    return False
                
                self.log_test("Quiz Evaluate", True, f"Quiz evaluated: {correct_count}/{3} correct ({expected_score}%)")
                return True
            else:
                self.log_test("Quiz Evaluate", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Quiz Evaluate", False, f"Exception: {str(e)}")
            return False
    
    def test_mark_protocol_complete(self):
        """Test POST /api/protocols/{id}/complete - mark a protocol as completed"""
        try:
            if not self.user_token:
                self.log_test("Mark Protocol Complete", False, "No user token available")
                return False
            
            headers = {"Authorization": f"Bearer {self.user_token}"}
            protocol_id = "bls-acls-2026"
            
            response = self.session.post(f"{BASE_URL}/protocols/{protocol_id}/complete", headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                
                if "message" not in data or "completed_protocols" not in data:
                    self.log_test("Mark Protocol Complete", False, "Missing response fields")
                    return False
                
                completed_protocols = data["completed_protocols"]
                if protocol_id not in completed_protocols:
                    self.log_test("Mark Protocol Complete", False, f"Protocol {protocol_id} not in completed list")
                    return False
                
                self.log_test("Mark Protocol Complete", True, f"Protocol marked complete: {protocol_id}")
                return True
            else:
                self.log_test("Mark Protocol Complete", False, f"HTTP {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Mark Protocol Complete", False, f"Exception: {str(e)}")
            return False
    
    def run_all_tests(self):
        """Run all backend tests in sequence"""
        print(f"🚀 Starting UP! Medical Protocols Backend API Tests")
        print(f"📍 Base URL: {BASE_URL}")
        print(f"⏰ Timeout: {TIMEOUT}s")
        print("=" * 80)
        
        # Test sequence following the review request
        tests = [
            ("Auth Flow", [
                self.test_auth_register,
                self.test_auth_login,
                self.test_auth_profile
            ]),
            ("Protocols", [
                self.test_get_protocols_list,
                self.test_get_free_protocol,
                self.test_get_premium_protocol_blocked
            ]),
            ("Subscription (MOCKED)", [
                self.test_subscription_upgrade,
                self.test_get_premium_protocol_allowed
            ]),
            ("Quiz Flow", [
                self.test_quiz_generate,
                self.test_quiz_evaluate
            ]),
            ("Protocol Management", [
                self.test_mark_protocol_complete
            ])
        ]
        
        total_tests = 0
        passed_tests = 0
        
        for category, test_functions in tests:
            print(f"\n📋 {category}")
            print("-" * 40)
            
            for test_func in test_functions:
                total_tests += 1
                if test_func():
                    passed_tests += 1
                time.sleep(0.5)  # Small delay between tests
        
        print("\n" + "=" * 80)
        print(f"📊 TEST SUMMARY")
        print(f"   Total Tests: {total_tests}")
        print(f"   Passed: {passed_tests}")
        print(f"   Failed: {total_tests - passed_tests}")
        print(f"   Success Rate: {(passed_tests/total_tests)*100:.1f}%")
        
        if passed_tests == total_tests:
            print("🎉 ALL TESTS PASSED!")
        else:
            print("⚠️  SOME TESTS FAILED - Check details above")
        
        return passed_tests, total_tests

def main():
    """Main test execution"""
    tester = BackendTester()
    passed, total = tester.run_all_tests()
    
    # Return appropriate exit code
    exit_code = 0 if passed == total else 1
    exit(exit_code)

if __name__ == "__main__":
    main()