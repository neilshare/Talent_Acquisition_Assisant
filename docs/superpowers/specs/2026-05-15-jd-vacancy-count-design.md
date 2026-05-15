# JD Vacancy Count Design

## Purpose

Add vacancy-count tracking to Job Description management so recruiters can store how many openings each JD represents and query a live summary from the database.

## Confirmed Requirements

- Each JD may have an optional vacancy count.
- Empty vacancy count means "not set" in the UI.
- Empty vacancy count is treated as `0` in aggregate vacancy totals.
- Vacancy count can be changed from the JD edit flow.
- The JD management page uses the selected layout: a page-header "query vacancies" action, a summary modal, and a vacancy-count column in the list.
- Summary statistics count only open JDs.
- Negative vacancy counts are invalid.

## User Experience

On the JD management page, the header actions include:

- "Query Vacancies"
- "Create JD"

The JD list adds a "Vacancy Count" column. Rows with a stored number show that number. Rows with no stored value show "Not set" / "未设置".

Clicking "Query Vacancies" calls the backend and opens a modal with:

- Open JD count
- JDs with vacancy count set
- JDs without vacancy count set
- Total vacancies

The JD detail/edit modal adds a numeric "Vacancy Count" input. The input is optional. Clearing it sends `null`; entering a value sends a non-negative integer.

## Backend Design

Add `vacancy_count` to the `jds` table as a nullable integer.

Update API models:

- `JDCreateRequest.vacancy_count: int | None = None`
- `JDUpdateRequest.vacancy_count: int | None = None`
- `JDResponse.vacancy_count: int | None = None`
- New `JDVacancySummaryResponse`

Validation:

- `vacancy_count` must be `None` or an integer greater than or equal to `0`.
- Invalid negative values should produce the existing FastAPI/Pydantic 422 behavior.

Add endpoint:

```http
GET /api/jds/vacancies/summary
```

Response shape:

```json
{
  "open_jds": 8,
  "jds_with_vacancy_count": 5,
  "jds_without_vacancy_count": 3,
  "total_vacancies": 16
}
```

The summary endpoint queries only `JobDescription.status == "open"`.

## Frontend Design

Update `frontend/src/api/types.ts` with:

- `JDResponse.vacancy_count: number | null`
- `JDVacancySummary`

Update `frontend/src/api/jds.ts` with:

- `getJDVacancySummary(): Promise<JDVacancySummary>`
- `createJD` and `updateJD` request payloads accepting optional `vacancy_count`

Update `frontend/src/pages/JDPage/index.tsx`:

- Add a "Query Vacancies" action next to "Create JD".
- Add `vacancy_count` column to the table.
- Add local state for summary modal, summary data, and summary loading.
- Add optional vacancy-count edit field.
- Preserve current behavior for create, detail open, edit save, and refresh.

Update `frontend/src/pages/JDPage/JDCreateModal.tsx`:

- Add optional vacancy-count input so new JDs can store the field immediately, while still allowing an empty value.

Update translations in `frontend/src/i18n/zh.json` and `frontend/src/i18n/en.json`.

## Data Flow

Create:

1. User creates a JD with or without vacancy count.
2. Frontend sends `vacancy_count` as an integer or `null`.
3. Backend stores the nullable integer and returns it in `JDResponse`.

Edit:

1. User opens JD detail and clicks edit.
2. Edit form loads existing `vacancy_count`.
3. User changes or clears the field.
4. Frontend sends updated value.
5. Backend validates and persists it.
6. List refresh shows the updated vacancy count.

Query:

1. User clicks "Query Vacancies".
2. Frontend calls `GET /api/jds/vacancies/summary`.
3. Backend aggregates open JDs.
4. Frontend opens the summary modal.

## Error Handling

- Backend rejects negative vacancy counts with 422.
- Frontend numeric input should prevent negative entry where practical.
- If the summary request fails, the existing API hook/notification pattern should show an error and keep the modal closed or show an empty error state.
- `null` and missing vacancy values are both treated as not set.

## Testing

Backend tests should cover:

- Creating a JD with `vacancy_count`.
- Creating a JD without `vacancy_count`.
- Updating a JD to set, change, and clear `vacancy_count`.
- Negative `vacancy_count` rejected with 422.
- Listing JDs includes `vacancy_count`.
- Summary endpoint counts only open JDs and treats null as 0.

Frontend verification should cover:

- TypeScript typecheck.
- JD management renders the new column and actions.
- Edit flow can set and clear vacancy count.
- Summary modal displays backend values.

## Out of Scope

- No automatic vacancy calculation from hires.
- No candidate-outcome subtraction.
- No change to match ranking logic.
- No vacancy history or audit log.
