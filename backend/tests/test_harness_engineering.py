import unittest
from app.services.deepseek_client import deepseek, repair_json_string, extract_outermost_json, coerce_resume_data, coerce_jd_data
from app.services.fallback_parser import heuristic_parse_resume, heuristic_parse_jd

class HarnessEngineeringTests(unittest.TestCase):
    
    def test_repair_json_single_quotes(self):
        malformed = "{'name': 'Alice', 'skills': ['Python', 'C++']}"
        repaired = repair_json_string(malformed)
        parsed = deepseek._parse_json(repaired)
        self.assertEqual(parsed["name"], "Alice")
        self.assertEqual(parsed["skills"], ["Python", "C++"])

    def test_repair_json_trailing_commas(self):
        malformed = '{"key": "value", "list": [1, 2, ],}'
        repaired = repair_json_string(malformed)
        parsed = deepseek._parse_json(repaired)
        self.assertEqual(parsed["key"], "value")
        self.assertEqual(parsed["list"], [1, 2])

    def test_repair_json_python_keywords(self):
        malformed = "{'a': None, 'b': True, 'c': False, 'd': NaN}"
        repaired = repair_json_string(malformed)
        parsed = deepseek._parse_json(repaired)
        self.assertIsNone(parsed["a"])
        self.assertTrue(parsed["b"])
        self.assertFalse(parsed["c"])
        self.assertIsNone(parsed["d"])

    def test_repair_json_unescaped_newlines(self):
        malformed = '{"summary": "This is line 1\nand this is line 2"}'
        repaired = repair_json_string(malformed)
        parsed = deepseek._parse_json(repaired)
        self.assertEqual(parsed["summary"], "This is line 1\nand this is line 2")

    def test_extract_outermost_json_with_garbage(self):
        conversational = "Here is the result: {'skills': ['ADAS'], 'years': 5} Let me know if you need more!"
        extracted = extract_outermost_json(conversational)
        parsed = deepseek._parse_json(extracted)
        self.assertEqual(parsed["skills"], ["ADAS"])
        self.assertEqual(parsed["years"], 5)

    def test_extract_outermost_json_markdown_block(self):
        markdown = "```json\n{\n  \"title\": \"ADAS Engineer\"\n}\n```"
        parsed = deepseek._parse_json(markdown)
        self.assertEqual(parsed["title"], "ADAS Engineer")

    def test_coerce_resume_data(self):
        dirty_data = {
            "skills": ["Python", {"skill": "C++", "years": "3.5", "level": "expert"}],
            "willing_to_relocate": "yes",
            "total_years_experience": "6.2",
            "work_experiences": ["Self-employed developer"],
            "summary": None
        }
        coerced = coerce_resume_data(dirty_data)
        self.assertEqual(len(coerced["skills"]), 2)
        self.assertEqual(coerced["skills"][0]["name"], "Python")
        self.assertEqual(coerced["skills"][1]["name"], "C++")
        self.assertEqual(coerced["skills"][1]["years"], 3.5)
        self.assertTrue(coerced["willing_to_relocate"])
        self.assertEqual(coerced["total_years_experience"], 6.2)
        self.assertEqual(coerced["work_experiences"][0]["description"], "Self-employed developer")
        self.assertEqual(coerced["summary"], "")

    def test_coerce_jd_data(self):
        dirty_data = {
            "required_skills": ["ADAS", {"name": "LQR", "min_years": "2"}],
            "min_total_years_experience": "5",
            "education_required": [{"school": "Tsinghua", "degree": "Master"}]
        }
        coerced = coerce_jd_data(dirty_data)
        self.assertEqual(len(coerced["required_skills"]), 2)
        self.assertEqual(coerced["required_skills"][0]["skill"], "ADAS")
        self.assertEqual(coerced["required_skills"][0]["importance"], "must_have")
        self.assertEqual(coerced["required_skills"][1]["skill"], "LQR")
        self.assertEqual(coerced["required_skills"][1]["min_years"], 2.0)
        self.assertEqual(coerced["min_total_years_experience"], 5.0)
        self.assertEqual(coerced["education_required"][0]["school"], "Tsinghua")

    def test_heuristic_resume_parser(self):
        resume_text = """
        李雷的个人简历
        工作经历：
        2019-06 至 2022-08：在北京智能控制公司担任高级规控算法工程师。主要负责ADAS规划控制和路径规划算法。
        2022-09 至今：在上海汽车集团负责速度规划和轨迹优化。拥有5年经验。
        教育背景：
        2015-09 至 2019-06：清华大学机械工程学士。
        熟练技能：
        精通 C/C++, Python. 熟悉 MPC, LQR, ROS, HIL 仿真。
        """
        parsed = heuristic_parse_resume(resume_text)
        self.assertIn("清华大学", [e.school for e in parsed.education])
        self.assertIn("本科", [e.degree for e in parsed.education])
        
        skills = [s.name for s in parsed.skills]
        self.assertIn("C/C++", skills)
        self.assertIn("Python", skills)
        self.assertIn("MPC", skills)
        self.assertIn("LQR", skills)
        
        # 应该推断出大约 5 年左右的经历
        self.assertIsNotNone(parsed.total_years_experience)
        self.assertGreaterEqual(parsed.total_years_experience, 4.5)
        self.assertEqual(parsed.seniority_level, "mid")

    def test_heuristic_jd_parser(self):
        jd_text = """
        资深自动驾驶规控算法工程师
        工作职责：
        1. 负责自动驾驶乘用车规控算法和路径规划研发。
        2. 配合HIL硬件在环仿真测试。
        任职要求：
        1. 必须具备5年以上相关工作经验。
        2. 精通 C/C++ 与 Python 语言。熟悉 MPC/LQR 运动控制。
        3. 硕士及以上学历，车辆工程或控制理论专业优先。
        """
        parsed = heuristic_parse_jd(jd_text)
        self.assertEqual(parsed.title, "资深自动驾驶规控算法工程师")
        self.assertGreaterEqual(parsed.min_total_years_experience, 5.0)
        
        required_skills = [s.skill for s in parsed.required_skills]
        self.assertIn("C/C++", required_skills)
        self.assertIn("Python", required_skills)
        self.assertIn("MPC", required_skills)
        self.assertIn("LQR", required_skills)
        self.assertEqual(parsed.seniority_level, "junior" if parsed.min_total_years_experience < 3 else ("senior" if parsed.min_total_years_experience >= 7 else "mid"))
