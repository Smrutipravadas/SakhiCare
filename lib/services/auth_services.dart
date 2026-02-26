import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:sakhi_care/services/token_storage.dart';

class ApiService {
  static const String baseUrl = "http://10.0.15.210:8000";
  // Use laptop IP when testing on real phone

  // ---------------- AUTH HEADERS ----------------
  static Future<Map<String, String>> authHeaders() async {
    final token = await TokenStorage.getToken();
    if (token == null) {
      throw Exception("User not logged in");
    }

    return {
      "Content-Type": "application/json",
      "Authorization": "Bearer $token",
    };
  }

  // ---------------- SIGNUP ----------------
  static Future<void> signup(String name, String email, String password) async {
    final response = await http.post(
      Uri.parse('$baseUrl/signup'),
      headers: {"Content-Type": "application/json"},
      body: jsonEncode({"name": name, "email": email, "password": password}),
    );

    if (response.statusCode != 200) {
      throw Exception("Signup failed");
    }
  }

  // ---------------- LOGIN ----------------
  static Future<void> login({
    required String email,
    required String password,
  }) async {
    final response = await http.post(
      Uri.parse('$baseUrl/login'),
      headers: {"Content-Type": "application/json"},
      body: jsonEncode({"email": email, "password": password}),
    );

    if (response.statusCode == 200) {
      final data = jsonDecode(response.body);
      await TokenStorage.saveToken(data["token"]);
    } else {
      throw Exception("Login failed");
    }
  }

  // ---------------- HEALTH LOG ----------------
  static Future<void> addHealthLog({
    required int mood,
    required double workHours,
    required double sleepHours,
    required double heightCm,
    required double weightKg,
    required String bloodGroup,
  }) async {
    final response = await http.post(
      Uri.parse("$baseUrl/health-log"),
      headers: await authHeaders(),
      body: jsonEncode({
        "mood": mood,
        "physical_work_hours": workHours,
        "sleep_hours": sleepHours,
        "height_cm": heightCm,
        "weight_kg": weightKg,
        "blood_group": bloodGroup,
      }),
    );

    if (response.statusCode != 200) {
      throw Exception(response.body);
    }
  }

  // ---------------- INSIGHTS ----------------
  static Future<Map<String, dynamic>> getInsights() async {
    final response = await http.get(
      Uri.parse("$baseUrl/insights"),
      headers: await authHeaders(),
    );

    if (response.statusCode == 200) {
      return jsonDecode(response.body);
    } else {
      throw Exception("Failed to load insights");
    }
  }

  // ---------------- PERIOD ----------------
  static Future<void> savePeriod({
    required DateTime lastPeriodStart,
    required int cycleLength,
    required int periodLength,
  }) async {
    final response = await http.post(
      Uri.parse("$baseUrl/period"),
      headers: await authHeaders(),
      body: jsonEncode({
        "last_period_start": lastPeriodStart.toIso8601String().split("T")[0],
        "cycle_length": cycleLength,
        "period_length": periodLength,
      }),
    );

    if (response.statusCode != 200) {
      throw Exception("Failed to save period");
    }
  }

  // ---------------- GET PERIOD ----------------
  static Future<Map<String, dynamic>> getPeriod() async {
    final response = await http.get(
      Uri.parse('$baseUrl/period'),
      headers: await authHeaders(),
    );

    if (response.statusCode == 200) {
      return jsonDecode(response.body);
    } else {
      throw Exception("Failed to fetch period data");
    }
  }

  // ---------------- ASK SAKHI ----------------
  static Future<String> askSakhi(String message) async {
    final response = await http.post(
      Uri.parse("$baseUrl/ask-sakhi"),
      headers: await authHeaders(),
      body: jsonEncode({"message": message}),
    );

    if (response.statusCode == 200) {
      final data = jsonDecode(response.body);
      return data["reply"];
    } else {
      throw Exception("Failed to talk to Sakhi");
    }
  }

  // ---------------- CARE CIRCLE ----------------
  static Future<void> saveCareCircle({
    required String name,
    required String phone,
    required String relation,
  }) async {
    final response = await http.post(
      Uri.parse("$baseUrl/care-circle"),
      headers: await authHeaders(),
      body: jsonEncode({"name": name, "phone": phone, "relation": relation}),
    );

    if (response.statusCode != 200) {
      throw Exception("Failed to save care circle");
    }
  }
}
