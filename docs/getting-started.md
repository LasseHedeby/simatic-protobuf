# Getting Started

This guide covers TIA Portal prerequisites, importing the `LProto` sources into an S7-1500 project, and installing native **`Shift+F1`** block documentation.

---

## 1. Recommended TIA Portal Project Settings

Configure your TIA Portal project per the Siemens PLC Programming Style Guide V2.1.0 (`PLC-ES001`–`ES009`, `PLC-GL002`):

| Setting | Recommended Value |
| :--- | :--- |
| **Editing / Reference Language** | `English (United States)` (`en-US`) |
| **Mnemonics** | International |
| **Block Access** | Optimized block access (`S7_Optimized_Access := 'TRUE'`) |
| **IEC Check** | Enabled (`PLC-ES006`) |
| **Automatic ENO Evaluation** | Enabled (`PLC-ES008`) |
| **Array Boundary Check** | Enabled (`PLC-ES009`) |
| **Target CPU** | SIMATIC S7-1500 (or PLCSIM / PLCSIM Advanced) |

---

## 2. Importing Sources Into TIA Portal

Download the release archive (`LProto_vX.Y.Z_Sources.zip`) or clone the repository, then add files under **External source files** in your S7-1500 PLC tree and run **Generate blocks from source** in dependency order:

### Step 1 — PLC Data Types (`src/LProto/01_Types/`)
1. `LProto_typeDiagnostics.udt`
2. `LProto_typeField.udt`

### Step 2 — Encoder Blocks (`src/LProto/02_Encoder/`)
1. Low-level pure FCs:
   - `LProto_ConvertZigZag.scl`
   - `LProto_EncodeVarint.scl`
   - `LProto_EncodeFixed32.scl`
   - `LProto_EncodeFixed64.scl`
   - `LProto_EncodeString.scl`
   - `LProto_EncodeBytes.scl`
2. Field dispatcher FC: `LProto_EncodeField.scl`
3. Main encoder FB: `LProto_EncodeMessage.scl`

### Step 3 — Decoder Blocks (`src/LProto/03_Decoder/`)
1. Low-level pure FCs:
   - `LProto_ConvertUnZigZag.scl`
   - `LProto_DecodeVarint.scl`
   - `LProto_DecodeFixed32.scl`
   - `LProto_DecodeFixed64.scl`
   - `LProto_DecodeBytes.scl`
   - `LProto_DecodeString.scl`
   - `LProto_SkipUnknownField.scl`
   - `LProto_FindFieldIndex.scl`
2. Field dispatcher FC: `LProto_DecodeField.scl`
3. Main decoder FB: `LProto_DecodeMessage.scl`

### Step 4 — Optional Round-Trip Demo (`examples/`)
- Import `examples/ExampleTelemetryCodec.scl` to verify nested encoding and zero-copy decoding in PLCSIM / PLCSIM Advanced.

---

## 3. Installing Native TIA Portal `Shift+F1` Help

Every GitHub Release includes `LProto_vX.Y.Z_TIA_UserDoc.zip` containing per-block PDFs pre-organized in Siemens' `UserFiles/UserDocumentation/en-US/` hierarchy.

### Option A — Project-Local Installation
1. Extract `LProto_vX.Y.Z_TIA_UserDoc.zip`.
2. Copy the `UserFiles/` directory into your TIA Portal project root (next to the `.apXX` project file).

### Option B — Central Cross-Project Directory
1. Extract `UserFiles/UserDocumentation` to a shared local or network path.
2. In TIA Portal, open **Options → Settings → General → User documentation**.
3. Enable **"Search for user-defined documentation in a central directory"** and select the extracted `UserDocumentation` folder.

Once installed, select any `LProto_*` block or Global Library type in TIA Portal and press **`Shift+F1`** to open its PDF reference immediately.
