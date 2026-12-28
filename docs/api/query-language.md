# Query language (`ql:1`)

The query language turns text into a filter. It is used by the filter editor
and can represent the same filter as the visual builder. Field availability
depends on the entity being filtered and the viewer's permissions.

The parser is error tolerant. It returns the valid part of a query together
with diagnostics, so callers can show a useful hint while a person is typing.

## Basics

Terms separated by whitespace are combined with AND. Use `OR`, `||`, or
parentheses for alternatives. Prefix a term with `-` or write `NOT ` to negate
it. The `-` form must be attached to its term.

```text
priority:high assignee:me
state:started OR state:unstarted
team:DQ (priority:high OR due<+1w)
-label:blocked
NOT is:closed
```

Field names are case-insensitive. Values preserve their case. Put values that
contain spaces or commas in double quotes. Inside a quoted value, `\"` writes a
quote and `\\` writes a backslash.

```text
status:"In Review"
project:"Web redesign"
label:"needs, review"
```

## Grammar

This is the complete `ql:1` grammar, including the printer additions.

```ebnf
query        = ws, [ or_expr ], ws ;
or_expr      = and_expr , { ws , or_kw , ws , and_expr } ;
and_expr     = unary , { ( ws , and_kw , ws | ws1 ) , unary } ;
unary        = { neg } , primary ;
neg          = "-" | ( not_kw , ws1 ) ;
primary      = "(" , ws , or_expr , ws , ")" | mention | term ;
term         = field_term | has_term | free_text ;
field_term   = field , [ "." , modifier ] , op , value_list
             | field , [ "." , quant ] , ":" , group_opt
             | field , "." , verb_cmp , ":" , cmp_args
             | field , ".with" , ":" , with_group ;
verb_cmp     = "eq" | "neq" | "in" | "nin" ;
cmp_args     = value_list | "(" , ")" ;
group_opt    = "(" , ws , [ or_expr , ws ] , ")" ;
with_group   = "(" , ws , member , { ws1 , member } , ws , ")" ;
member       = "." , verb_cmp , ":" , cmp_args
             | ".null" , ":" , bool_kw
             | "." , quant , ":" , group_opt
             | field_term ;
has_term     = ( "has" | "no" ) , ":" , field ;
mention      = "@" , ( field , ":" , value_list | word ) ;
free_text    = word | phrase ;
field        = ident , { "." , ident } ;
modifier     = "contains" | "rcontains" | "icontains" | "starts" | "ends" | "eqi" ;
quant        = "some" | "every" | "none" ;
op           = ":" | "=" | "!=" | "!:" | "<" | "<=" | ">" | ">=" ;
value_list   = value , { "," , value } ;
value        = word | phrase | duration | date | number | bool_kw ;
phrase       = '"' , { character | '\\"' | "\\\\" } , '"' ;
duration     = [ "+" | "-" ] , ( iso_duration | short_duration ) ;
short_duration = digit+ , ( "m" | "h" | "d" | "w" | "mo" | "y" ) ;
date         = digit4 , "-" , digit2 , "-" , digit2 , [ "T" , time , [ zone ] ]
             | "today" | "yesterday" | "tomorrow" ;
bool_kw      = "true" | "false" ;
or_kw        = "OR" | "or" | "||" ;
and_kw       = "AND" | "and" | "&&" ;
not_kw       = "NOT" | "not" ;
ws           = { " " | "\t" | "\n" } ;
ws1          = ( " " | "\t" | "\n" ) , ws ;
```

`word` accepts Unicode letters and numbers plus `_`, `-`, `.`, `@`, `/`, `#`,
`*`, and `+`. A keyword is an operator only between terms, so a field named
`or` remains a field when it is immediately followed by an operator.

The maximum source length is 8,192 bytes, with at most 50 terms and 6 nested
groups.

## Fields and comparisons

The field registry determines which keys and comparisons are valid for an
issue, project, or customer. Common forms are:

| Form | Meaning |
| --- | --- |
| `field:value` | Equality for identifiers, enums, numbers, booleans, and dates. On a string, case-insensitive contains. A comma-separated list becomes `in`. |
| `field=value` | Exact equality. For strings it is case-sensitive. |
| `field!=value` or `field!:value` | Null-safe inequality. A list becomes `nin`. |
| `field<value`, `field<=value`, `field>value`, `field>=value` | Numeric or date comparison. |
| `field.contains:value` | Case-sensitive contains, except fields that are case-insensitive only. |
| `field.rcontains:value` | Verbatim contains where `.contains` would be case-insensitive. |
| `field.icontains:value` | Case-insensitive contains. |
| `field.starts:value`, `field.ends:value` | Prefix or suffix comparison. |
| `field.eqi:value` | Case-insensitive exact equality. |

Use direct comparators when the exact comparator matters:

```text
assignee.eq:me
state.in:started,unstarted
state.nin:()
label.in:"bug, regression",urgent
```

Direct comparators use `:`. `eq` and `neq` take one value. `in` and `nin` take
one or more values, or `()` for an empty list. They do not apply field sugar:
`assignee.eq:me` compares the literal value `me` rather than using the
assignee shorthand.

## Short forms

The parser expands the following common forms before a filter is run:

| Text | Meaning |
| --- | --- |
| `assignee:me` | Items assigned to the current viewer. |
| `assignee:alice` | Assignee name match. |
| `label:bug` | Label name match. |
| `status:started` | Status category match. |
| `status:"In Review"` | Case-insensitive status-name match. |
| `team:DQ` | Team match. |
| `priority:urgent`, `high`, `medium`, `low`, `none` | Priority value. |
| `type:bug` | Issue-type name match. |
| `project:"Web redesign"` | Project name match. |
| `cycle:current` | The current cycle for each issue's team. |
| `parent:DQ-12` | Parent issue match. |
| `cf.<key>:value` | Custom-field key, expanded to `custom_fields.<key>`. |
| `is:open`, `is:closed`, `is:unassigned` | State or assignment shortcuts. |
| `has:attachments` | At least one attachment. |

`me` is a special value in viewer-aware fields such as `assignee` and
`subscriber`. It means the person running the filter. In a view subscription
matcher, it means that subscriber.

Free text is also a filter. For example, `login "access denied" -timeout`
uses search terms, a quoted phrase, and an excluded word. `@name` and
`@field:value` are inline mention filters. A bare mention is resolved in this
order: team key, user, status, label, priority, then issue type. If it is
ambiguous, it stays text and the parser reports a warning.

## Relations and quantifiers

Related fields accept a nested filter. An unqualified group means `some`.

```text
labels:(name:bug)
assignee.some:(name:alice)
labels.none:(name:blocked)
assignee.every:(name:alice)
```

`some` means at least one related record matches. `none` means no related
record matches. `every` means no related record fails to match, so it is true
for an empty relation. `field:()` and `field.some:()` are empty relation
filters; `field.none:()` and `field.every:()` are valid empty quantifier
filters too.

Use `.with` to put several conditions on one relation key. Members beginning
with `.` apply to that relation key; other members apply to fields on the
related entity. Members are ANDed and a member name can appear only once.

```text
labels.with:(.in:bug,urgent name.starts:release)
assignee.with:(.null:false name.starts:alice)
```

The printer orders `.with` members and uses the direct form when only one
member remains. `with` is reserved as a nested field name. An empty `.with:()`
is invalid. Negating `.with` and negating `every:()` is not supported.

## Dates and relative dates

Dates may be `YYYY-MM-DD` or an RFC 3339 date-time. Relative dates can use an
ISO 8601 duration or a short duration. A leading `-` is in the past and `+`
is in the future.

```text
due<+1w
created_at>=-P2W
updated_at>-2w
due:today
start_date<=P1M
```

Short `m` means minutes and `mo` means months. `today`, `tomorrow`, and
`yesterday` are accepted input forms. The printer writes canonical ISO
durations, such as `-P2W`.

Relative values are resolved once per request in the workspace time zone.
Calendar units use local calendar arithmetic, while hours, minutes, and
seconds are elapsed time. A relative date in a saved view is resolved again on
each run. The years component is limited to 100; resolved dates must be in
years 1 through 9999.

For a date field, a relative value is compared as a date in the workspace time
zone. For a timestamp, range comparisons use the instant. Equality with a
date-only or relative value means the whole local day.

## Negation and printing

Negation is pushed into the filter rather than stored as a separate node. It
changes comparisons such as equality to inequality and `some` to `none`.
Parenthesize alternatives when needed:

```text
-(priority:high OR priority:urgent)
NOT label:blocked
-title.rcontains:"draft"
```

The printer emits canonical text: fields are ordered by the registry, AND is
flat, OR groups are parenthesized, lists are comma-joined, and values are
quoted only when required. A valid filter that exceeds the language limits,
or a scalar field with an empty object, has no text form and is shown as JSON
only.

## Diagnostics

Diagnostics use UTF-16 offsets so editors can underline the relevant text.
The implemented codes are:

| Code | When it is reported |
| --- | --- |
| `ql.unterminated_string` | A quoted value is not closed. |
| `ql.unexpected_token` | Text is not valid in its current position. |
| `ql.unbalanced_paren` | A parenthesis has no matching partner. |
| `ql.empty_group` | A required group has no content. |
| `ql.unknown_field` | The field is not in the entity registry. |
| `ql.bad_operator_for_type` | The field does not support that operator. |
| `ql.unknown_value` | A value is not valid for the field. |
| `ql.ambiguous_value` | A value has more than one possible meaning. |
| `ql.bad_number` | A numeric value cannot be read. |
| `ql.bad_date` | A date is not valid. |
| `ql.bad_duration` | A relative duration is not valid. |
| `ql.too_deep` | Nesting exceeds 6 levels. |
| `ql.too_complex` | The text exceeds a query limit. |
| `ql.field_forbidden` | The viewer cannot use the field. |
| `ql.every_not_allowed` | The relation does not allow `every`. |
| `ql.negation_unsupported` | A supported form cannot be negated. |
| `ql.ambiguous_mention` | A bare `@` mention matches more than one kind of value. |

Where available, diagnostics include a hint and suggested field or value.
