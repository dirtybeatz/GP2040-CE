diff --git a/root/worktrees/GP2040-und-Makro-Studio/scripts/validate_repo.py b/root/worktrees/GP2040-und-Makro-Studio/scripts/validate_repo.py
index 0000000..0000000 100644
--- a/root/worktrees/GP2040-und-Makro-Studio/scripts/validate_repo.py
+++ b/root/worktrees/GP2040-und-Makro-Studio/scripts/validate_repo.py
@@ -349,11 +349,9 @@
         report.warn(path, "JSON-Array ist leer.")
         return
 
-    found = walk_and_validate_macros(data, path, "", report)
-    if found > 0:
-        return
-
-    # Sonderfall: Bank-/Index-Datei (z. B. Makros/banks.json)
+    # Bank-/Index-Datei (z. B. Makros/banks.json): Diese Datei enthält
+    # benannte Makro-Slots mit einer eigenen "steps"-Form und keine
+    # GP2040-CE-Makroobjekte mit "macroInputs" oder "inputs"/"duration".
     if path.name.lower() == "banks.json":
         if not data:
             report.warn(path, "banks.json ist leer.")
@@ -361,6 +359,10 @@
             check_json_references(data, path, repo_root, report)
         return
 
+    found = walk_and_validate_macros(data, path, "", report)
+    if found > 0:
+        return
+
     # Fallback: unbekannte Struktur mit konkreten Keys melden
     if isinstance(data, dict):
         keys_preview = list(data.keys())[:10]
