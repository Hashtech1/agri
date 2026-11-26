# Expert Portal

Open **/expert** and sign in with an expert account. Public registration only creates farmer accounts. A super administrator can provision an expert from **/admin → Administrators and experts → Add expert**, or on the server:

```bash
python scripts/create_admin.py --email expert@example.org --role expert
```

The Expert Portal provides:

- **Knowledge sources:** cited references with organization, URL, publication date, and notes.
- **Diagnosis guides:** disease description, symptoms, diagnostic signs, similar diseases, and identification guidance.
- **Treatments:** cultural, biological, chemical, or other measures. Chemical treatments require a source and safety information.
- **Prevention:** disease-specific guidance by prevention category, crop, growth stage, and conditions.
- **Recommendations:** crop management, irrigation, and fertilizer advice with optional crop, growth stage, environmental conditions, and source.

Disease labels are restricted to the classes loaded by the current disease model. Optional crop-specific entries must reference a crop in the crop catalog. Changes record the acting expert in the audit log and append a knowledge revision snapshot. Knowledge records can be deactivated rather than deleted.

The portal's knowledge records are not yet used to alter automated diagnosis results or displayed in the Farmer Portal; those integrations are separate work. The image model remains the source of disease predictions.

Keep the application and database connection server-side. The Supabase browser keys are not used by this portal.
