# Running & Reading `app2` (Blood Arch Guide Walkthrough)

The code from `Blood—TechnicalReference_ArchGuide.pdf` is organized into two folders inside `d:\gitFolders\ostep-homework\blood_hardway\`:

- `app2\` — A working, buildable Blood `0.0.30` application (`package.blood` + `src\main.blood` + compiled `app2.exe`).
- `pdf_snippets\` — The verbatim code snippets extracted from the PDF, kept outside `app2\` because `blood` loads every `.blood` file inside a package directory and several PDF listings use illustrative/older `v0.0.x` syntax or are clipped at page boundaries.

---

## 1. Check, Build, and Execute (`cmd.exe`)

1. Open Windows Command Prompt (`cmd.exe`) and move into `app2`:

```bat
cd /d d:\gitFolders\ostep-homework\blood_hardway\app2
```

2. Run incremental type, ownership, and effect checking:

```bat
blood check
```

Expected result: `ok: check`.

3. Build the native executable with `blood build` (pass the entry file `src/main.blood` and output `-o app2.exe`):

```bat
blood build src/main.blood -o app2.exe
```

Expected result: `ok: built app2.main.main -> app2.exe`.

4. Execute the compiled binary:

```bat
app2.exe
```

Expected output:

```text
=== Blood Arch Guide: Runnable Code Walkthrough ===

[1. Enum/Match] Pending=waiting | Ready=processed 42 bytes | Failed=error: bad header
[2. Ownership] tag count after mut/move = 2
[3. Control Flow] classify(88)=B | sum_to(10)=55
[4. Struct/Impl] BankAccount(Alice) withdraw(30)=true | balance=120
[5. Shape Area] Circle(2.0)=12.5663706 | Rect(3.0,4.0)=12.0
[6. Algorithms] is_prime(29)=true | fib(10)=55
```

5. *(Optional)* Run unit/property tests or build a C-compatible shared library with a generated header:

```bat
blood test
```

```bat
blood build src/main.blood --emit cdylib --emit-header out.h -o app2.dll
```

---

## 2. Reading `app2\src\main.blood` Alongside the Output

Open `d:\gitFolders\ostep-homework\blood_hardway\app2\src\main.blood` in your editor and read each numbered section top-to-bottom while matching it to the printed lines from `app2.exe`:

1. **`ParseState` & `describe(...)` (`[1. Enum/Match]`)**
   - Shows tagged `enum` variants (`Pending`, `Ready(u64)`, `Failed(str)`) and exhaustive `match` arms with string interpolation (`"$n"`, `"$e"`).
2. **`push_tag(...)` & `count_tags(...)` (`[2. Ownership]`)**
   - Shows Blood's call-site ownership rules: `mut tags` grants an exclusive mutable borrow to `Vec.push`, `move "systems"` transfers ownership into the vector, and `count_tags(tags)` borrows read-only.
3. **`classify(...)` & `sum_to(...)` (`[3. Control Flow]`)**
   - Shows expression-returning `if / else if / else` and a `while` loop accumulator. Notice that in Blood `0.0.30`, locals declared with `let` are mutable by default (`let mut` was removed).
4. **`BankAccount` & `BankAccount.*` methods (`[4. Struct/Impl]`)**
   - Shows encapsulation with associated methods (`BankAccount.new`, `BankAccount.deposit`, `BankAccount.withdraw`, `BankAccount.balance`).
   - Note two Blood `0.0.30` differences compared to the PDF's illustrative syntax:
     - Associated methods are written individually as `pub fn BankAccount.deposit(mut acc: BankAccount, ...)` with a named receiver instead of `impl BankAccount { ... }` with `self`.
     - `BankAccount.new(move owner: str, ...)` marks `owner` with `move` so ownership transfers into the struct.
5. **`Shape` & `area(...)` (`[5. Shape Area]`)**
   - Shows enum-based polymorphism (`Circle(f64)` and `Rect(f64, f64)`).
6. **`is_prime(...)` & `fib(...)` (`[6. Algorithms]`)**
   - Shows a `while` primality loop and a `for _ in 0..n` iterative Fibonacci loop.

---

## 3. Reading the Remaining PDF Snippets (`pdf_snippets\`)

Once you understand `app2\src\main.blood`, read the remaining extracted files in `d:\gitFolders\ostep-homework\blood_hardway\pdf_snippets\` in order:

1. `pdf_snippets\drills.blood` — Section 1 Drills 3–5 (`fails`, `?`, `??`).
2. `pdf_snippets\exercises.blood` — Section 6 Exercises 1–10 (including composition via `AuditedAccount` and `service Notifier`).
3. `pdf_snippets\core_features.blood` — Section 2 (`needs`/`provide` with `MemFs`, refinement types, `std.Tape` property tests, `race`, `@derive`).
4. `pdf_snippets\ffi_interop.blood` — Section 4.1 (`extern service` and `@export`).
5. `pdf_snippets\problems_*.blood` — Section 7 algorithmic and systems problems.

To experiment with another snippet from `pdf_snippets\`, copy it into `app2\src\main.blood` (updating any older `v0.0.x` syntax such as `let mut` -> `let`, `impl Type` -> `fn Type.method(p: Type)`, and `/* */` -> `//`), call it inside `pub fn main()`, and re-run `blood check`, `blood build src/main.blood -o app2.exe`, and `app2.exe`.
