package builder

import (
	"fmt"
	"slices"
	"strings"

	"github.com/pb33f/go-yaml"
	"github.com/pb33f/libopenapi/datamodel/high/base"
	v3 "github.com/pb33f/libopenapi/datamodel/high/v3"
	"github.com/pb33f/libopenapi/orderedmap"

	"github.com/sumup/sumup-py/codegen/pkg/extension"
)

func deprecationDetails(extensions *orderedmap.Map[string, *yaml.Node]) (string, map[string]string) {
	details, _ := extension.Get[map[string]string](extensions, "x-deprecation")
	description := strings.TrimSpace(details["description"])
	if description == "" {
		description, _ = extension.Get[string](extensions, "x-deprecation-notice")
	}
	return description, details
}

func deprecationNotice(op *v3.Operation) string {
	description, details := deprecationDetails(op.Extensions)
	var parts []string
	if description = strings.Join(strings.Fields(description), " "); description != "" {
		parts = append(parts, description)
	}
	if date := strings.TrimSpace(details["date"]); date != "" {
		parts = append(parts, "Deprecation on "+date+".")
	}
	if sunset := strings.TrimSpace(details["sunset"]); sunset != "" {
		parts = append(parts, "Sunset on "+sunset+".")
	}
	if successor := strings.TrimSpace(details["successor-version"]); successor != "" {
		parts = append(parts, "Use "+successor+" instead.")
	}
	if documentation := strings.TrimSpace(details["documentation"]); documentation != "" {
		parts = append(parts, "See "+documentation)
	}
	if len(parts) == 0 && op.Deprecated != nil && *op.Deprecated {
		return "This method is deprecated."
	}
	return strings.Join(parts, " ")
}

// methodDoc builds the operation docstring for both client variants.
func methodDoc(operation *v3.Operation, responses []Response, notice string) string {
	out := new(strings.Builder)

	if operation.Summary != "" {
		fmt.Fprintf(out, "%s\n\n", operation.Summary)
	}

	fmt.Fprintf(out, "%s\n", operation.Description)

	if operation.ExternalDocs != nil {
		extDescription := operation.ExternalDocs.Description
		if extDescription == "" {
			extDescription = "See"
		}

		fmt.Fprintf(out, "\n%s: %s\n", extDescription, operation.ExternalDocs.URL)
	}

	if raisesDoc := methodRaisesDoc(responses); raisesDoc != "" {
		fmt.Fprintf(out, "\n\n%s", raisesDoc)
	}

	doc := formatDoc(out.String())
	if notice == "" {
		return doc
	}
	if operation.Deprecated != nil && *operation.Deprecated {
		notice = "Deprecated: " + notice
	}
	// The template embeds the text in a triple-single-quoted docstring.
	escaped := strings.ReplaceAll(escapePythonDocString(notice), "'", "\\'")
	return doc + "\n\n" + escaped
}

func methodRaisesDoc(responses []Response) string {
	errorDescriptions := make([]string, 0, len(responses))

	for _, response := range responses {
		if !response.IsErr {
			continue
		}

		description := response.ErrDescription
		if description == "" {
			description = "the API returns an error response"
		}
		description += fmt.Sprintf(" (raises %s)", response.ErrorType())

		if response.IsDefault {
			errorDescriptions = append(errorDescriptions, description)
			continue
		}

		errorDescriptions = append(errorDescriptions, fmt.Sprintf("%d: %s", response.Code, description))
	}

	out := new(strings.Builder)
	out.WriteString("Raises:\n    APITimeoutError: The request timed out.\n    APIConnectionError: The request failed because of a connection error.\n")
	if len(errorDescriptions) == 0 {
		out.WriteString("    APIError: Raised when the API returns an unexpected response.")
		return out.String()
	}

	out.WriteString("    APIError: Raised when the API returns one of the documented error responses:\n")
	for _, description := range errorDescriptions {
		fmt.Fprintf(out, "        %s\n", description)
	}
	out.WriteString("        Unexpected response statuses also raise this exception.")

	return out.String()
}

// schemaDoc creates godoc for a schema.
func schemaDoc(name string, schema *base.Schema) string {
	out := new(strings.Builder)

	if schema.Description != "" {
		fmt.Fprint(out, schema.Description)
	} else {
		fmt.Fprintf(out, "%s is a schema definition.", name)
	}

	writeSchemaMetainfo(out, schema)

	return formatDoc(out.String())
}

// schemaPropertyGodoc creates godoc for a schema property.
func schemaPropertyGodoc(s *base.Schema) string {
	out := new(strings.Builder)

	fmt.Fprint(out, strings.TrimSpace(s.Description))

	writeSchemaMetainfo(out, s)

	return formatDoc(out.String())
}

// parameterPropertyDoc creates godoc for a request parameter property.
func parameterPropertyDoc(s *base.Schema) string {
	out := new(strings.Builder)

	fmt.Fprint(out, strings.TrimSpace(s.Description))

	return formatDoc(out.String())
}

// writeSchemaMetainfo writes additional schema metainfo such as validations
// into the output.
func writeSchemaMetainfo(out *strings.Builder, schema *base.Schema) {
	if schema.ReadOnly != nil && *schema.ReadOnly {
		fmt.Fprintf(out, "\nRead only")
	}

	if schema.WriteOnly != nil && *schema.WriteOnly {
		fmt.Fprintf(out, "\nWrite only")
	}

	// add format but only if it can't be inferred from the type itself
	if !slices.Contains([]string{"", "date-time", "float"}, schema.Format) {
		fmt.Fprintf(out, "\nFormat: %v", schema.Format)
	}

	if schema.Default != nil {
		if def, err := yaml.Marshal(schema.Default); err == nil {
			fmt.Fprintf(out, "\nDefault: %s", def)
		}
	}

	// strings
	if schema.MinLength != nil {
		fmt.Fprintf(out, "\nMin length: %v", *schema.MinLength)
	}
	if schema.MaxLength != nil {
		fmt.Fprintf(out, "\nMax length: %v", *schema.MaxLength)
	}
	if schema.Pattern != "" {
		fmt.Fprintf(out, "\nPattern: %v", schema.Pattern)
	}

	// numbers
	if schema.Minimum != nil {
		fmt.Fprintf(out, "\nMin: %v", *schema.Minimum)
	}
	if schema.Maximum != nil {
		fmt.Fprintf(out, "\nMax: %v", *schema.Maximum)
	}
	if schema.MultipleOf != nil {
		fmt.Fprintf(out, "\nMultiple of: %v", *schema.MultipleOf)
	}

	// arrays
	if schema.UniqueItems != nil && *schema.UniqueItems {
		fmt.Fprintf(out, "\nUnique items only")
	}
	if schema.MinItems != nil {
		fmt.Fprintf(out, "\nMin items: %v", *schema.MinItems)
	}
	if schema.MaxItems != nil {
		fmt.Fprintf(out, "\nMax items: %v", *schema.MaxItems)
	}

	// objects
	if schema.MinProperties != nil {
		fmt.Fprintf(out, "\nMin properties: %v", *schema.MinProperties)
	}
	if schema.MaxProperties != nil {
		fmt.Fprintf(out, "\nMax properties: %v", *schema.MaxProperties)
	}

	if schema.ExternalDocs != nil {
		extDescription := schema.ExternalDocs.Description
		if extDescription == "" {
			extDescription = "See"
		}

		fmt.Fprintf(out, "\n%s: %s", extDescription, schema.ExternalDocs.URL)
	}

	if schema.Deprecated != nil && *schema.Deprecated {
		notice, _ := deprecationDetails(schema.Extensions)
		if notice == "" {
			notice = "this operation is deprecated"
		}
		fmt.Fprintf(out, "\nDeprecated: %s", notice)
	}
}

// splitDocString inserts newlines into doc comments at approximately 100 character intervals.
func formatDoc(s string) string {
	out := new(strings.Builder)

	var written int
	for _, subStr := range strings.SplitAfter(s, " ") {
		if written > 100 {
			// Remove trailing space if inserting a newline.
			out.WriteString(strings.TrimSuffix(subStr, " "))
			written = 0

			continue
		}

		ct, _ := out.WriteString(subStr)
		written += ct

		if strings.Contains(subStr, "\n") {
			written = 0
		}
	}

	return escapePythonDocString(strings.TrimSpace(out.String()))
}

func escapePythonDocString(s string) string {
	s = strings.ReplaceAll(s, "\\", "\\\\")
	return s
}
