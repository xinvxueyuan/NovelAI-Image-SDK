// C++ wrapper for the NovelAI Image SDK C ABI.
//
// The wrapper is header-only and has no JSON dependency: every call takes a
// JSON string and returns the `value` of the envelope as a JSON string. Use
// whichever JSON library your project already has (nlohmann/json, RapidJSON,
// simdjson, ...) to build requests and parse results. The field names are the
// same snake_case names the Python, Kotlin, Swift, Node and .NET bindings use.
//
// Link against the packaged `novelai_image_sdk_c` native library for the current platform.
// On Windows the release pairs an import library with a runtime DLL.

#pragma once

#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <string>
#include <utility>

extern "C" {

struct NaiBuffer {
    unsigned char* data;
    std::size_t len;
    std::size_t cap;
};

struct NaiClient;

NaiClient* nai_client_new(const char* payload, NaiBuffer* error);
int nai_call(const NaiClient* client, const char* method, const char* payload, NaiBuffer* out);
void nai_buffer_free(NaiBuffer* buffer);
void nai_client_free(NaiClient* client);

}

namespace novelai {
namespace detail {

inline std::string take(NaiBuffer& buffer) {
    std::string value;
    if (buffer.data != nullptr && buffer.len != 0) {
        value.assign(reinterpret_cast<const char*>(buffer.data), buffer.len);
    }
    nai_buffer_free(&buffer);
    return value;
}

inline void append_utf8(std::string& out, unsigned int code) {
    if (code < 0x80) {
        out.push_back(static_cast<char>(code));
    } else if (code < 0x800) {
        out.push_back(static_cast<char>(0xC0 | (code >> 6)));
        out.push_back(static_cast<char>(0x80 | (code & 0x3F)));
    } else if (code < 0x10000) {
        out.push_back(static_cast<char>(0xE0 | (code >> 12)));
        out.push_back(static_cast<char>(0x80 | ((code >> 6) & 0x3F)));
        out.push_back(static_cast<char>(0x80 | (code & 0x3F)));
    } else {
        out.push_back(static_cast<char>(0xF0 | (code >> 18)));
        out.push_back(static_cast<char>(0x80 | ((code >> 12) & 0x3F)));
        out.push_back(static_cast<char>(0x80 | ((code >> 6) & 0x3F)));
        out.push_back(static_cast<char>(0x80 | (code & 0x3F)));
    }
}

// Extract one top-level string field. The SDK's envelopes are small and flat,
// so a full JSON parser would be dead weight in a header-only wrapper.
inline std::string string_field(const std::string& json, const std::string& key) {
    const std::string needle = "\"" + key + "\":";
    auto position = json.find(needle);
    if (position == std::string::npos) {
        return {};
    }
    position += needle.size();
    if (position >= json.size() || json[position] != '"') {
        return {};
    }
    ++position;
    std::string value;
    while (position < json.size()) {
        const char character = json[position++];
        if (character == '"') {
            break;
        }
        if (character != '\\' || position >= json.size()) {
            value.push_back(character);
            continue;
        }
        const char escape = json[position++];
        switch (escape) {
            case 'n': value.push_back('\n'); break;
            case 'r': value.push_back('\r'); break;
            case 't': value.push_back('\t'); break;
            case 'b': value.push_back('\b'); break;
            case 'f': value.push_back('\f'); break;
            case 'u': {
                if (position + 4 > json.size()) {
                    return value;
                }
                const auto code = std::stoul(json.substr(position, 4), nullptr, 16);
                position += 4;
                append_utf8(value, static_cast<unsigned int>(code));
                break;
            }
            default: value.push_back(escape); break;
        }
    }
    return value;
}

}  // namespace detail

/// A failure reported by the SDK.
class Error : public std::runtime_error {
public:
    explicit Error(std::string envelope)
        : std::runtime_error(detail::string_field(envelope, "reason")),
          envelope_(std::move(envelope)) {}

    /// The raw `{"ok":false,"error":{...}}` envelope.
    const std::string& json() const noexcept { return envelope_; }
    /// validation, authentication, missing-token, ... or internal.
    std::string kind() const { return detail::string_field(envelope_, "kind"); }
    /// NovelAI's error code when known.
    std::string code() const { return detail::string_field(envelope_, "code"); }
    /// NovelAI's documented explanation for code().
    std::string explanation() const { return detail::string_field(envelope_, "explanation"); }

private:
    std::string envelope_;
};

/// A NovelAI client. Safe for concurrent use.
class Client {
public:
    /// `credentials` is `{"token":"..."}` or
    /// `{"username":"...","password":"..."}`; `options` may be empty.
    explicit Client(const std::string& credentials, const std::string& options = {}) {
        std::string payload = "{\"credentials\":" + credentials;
        if (!options.empty()) {
            payload += ",\"options\":" + options;
        }
        payload += "}";
        NaiBuffer error{nullptr, 0, 0};
        handle_ = nai_client_new(payload.c_str(), &error);
        if (handle_ == nullptr) {
            throw Error(detail::take(error));
        }
    }

    ~Client() { reset(); }

    Client(Client&& other) noexcept : handle_(std::exchange(other.handle_, nullptr)) {}
    Client& operator=(Client&& other) noexcept {
        if (this != &other) {
            reset();
            handle_ = std::exchange(other.handle_, nullptr);
        }
        return *this;
    }

    Client(const Client&) = delete;
    Client& operator=(const Client&) = delete;

    /// Call a method; returns the envelope's `value` as JSON.
    std::string call(const std::string& method, const std::string& payload = {}) {
        NaiBuffer out{nullptr, 0, 0};
        const int status = nai_call(
            handle_, method.c_str(), payload.empty() ? nullptr : payload.c_str(), &out);
        if (status != 0) {
            throw Error(R"({"ok":false,"error":{"kind":"internal","reason":"nai_call failed"}})");
        }
        auto envelope = detail::take(out);
        if (envelope.find("\"ok\":true") == std::string::npos) {
            throw Error(std::move(envelope));
        }
        return value_of(envelope);
    }

    std::string generate(const std::string& request) { return call("generate", request); }

    std::string collect_generation(const std::string& request, std::uint32_t max_events) {
        return call("collect_generation",
                    "{\"request\":" + request + ",\"max_events\":" + std::to_string(max_events) + "}");
    }

    std::string resolve_request(const std::string& request) {
        return call("resolve_request", request);
    }

    std::string estimate_anlas_cost(const std::string& request, bool opus = false) {
        return call("estimate_anlas_cost",
                    "{\"request\":" + request + ",\"opus\":" + (opus ? "true" : "false") + "}");
    }

    std::string encode_vibe(const std::string& reference, double information_extracted,
                            const std::string& model = {}) {
        std::string payload = "{\"reference\":" + quote(reference) +
                              ",\"information_extracted\":" + number(information_extracted);
        if (!model.empty()) {
            payload += ",\"model\":" + quote(model);
        }
        return call("encode_vibe", payload + "}");
    }

    std::string upscale(const std::string& image_base64, std::uint32_t factor = 4,
                        const std::string& model = {}) {
        std::string payload = "{\"image_base64\":" + quote(image_base64) +
                              ",\"factor\":" + std::to_string(factor);
        if (!model.empty()) {
            payload += ",\"model\":" + quote(model);
        }
        return call("upscale", payload + "}");
    }

    std::string annotate(const std::string& image_base64, const std::string& model) {
        return call("annotate",
                    "{\"image_base64\":" + quote(image_base64) + ",\"model\":" + quote(model) + "}");
    }

    std::string director(const std::string& tool, const std::string& image_base64,
                         const std::string& prompt = {}, std::uint32_t defry = 0,
                         const std::string& emotion = {}, std::uint8_t emotion_level = 1) {
        std::string payload = "{\"tool\":" + quote(tool) + ",\"image_base64\":" +
                              quote(image_base64) + ",\"prompt\":" + quote(prompt) +
                              ",\"defry\":" + std::to_string(defry) +
                              ",\"emotion_level\":" + std::to_string(emotion_level);
        if (!emotion.empty()) {
            payload += ",\"emotion\":" + quote(emotion);
        }
        return call("director", payload + "}");
    }

    std::string suggest_tags(const std::string& prompt, const std::string& model = {},
                             const std::string& language = {}) {
        std::string payload = "{\"prompt\":" + quote(prompt);
        if (!model.empty()) {
            payload += ",\"model\":" + quote(model);
        }
        if (!language.empty()) {
            payload += ",\"language\":" + quote(language);
        }
        return call("suggest_tags", payload + "}");
    }

    std::string subscription() { return call("get_subscription"); }
    std::string user_data() { return call("get_user_data"); }

    /// Escape a string for embedding in a JSON document.
    static std::string quote(const std::string& value) {
        std::string out = "\"";
        for (const char character : value) {
            switch (character) {
                case '"': out += "\\\""; break;
                case '\\': out += "\\\\"; break;
                case '\n': out += "\\n"; break;
                case '\r': out += "\\r"; break;
                case '\t': out += "\\t"; break;
                default:
                    if (static_cast<unsigned char>(character) < 0x20) {
                        static const char* digits = "0123456789abcdef";
                        out += "\\u00";
                        out += digits[(character >> 4) & 0xF];
                        out += digits[character & 0xF];
                    } else {
                        out += character;
                    }
            }
        }
        return out + "\"";
    }

private:
    static std::string number(double value) {
        char buffer[32];
        const auto written = std::snprintf(buffer, sizeof(buffer), "%.17g", value);
        return std::string(buffer, written > 0 ? static_cast<std::size_t>(written) : 0);
    }

    static std::string value_of(const std::string& envelope) {
        const std::string needle = "\"value\":";
        const auto position = envelope.find(needle);
        if (position == std::string::npos) {
            return {};
        }
        auto start = position + needle.size();
        auto end = envelope.rfind('}');
        if (end == std::string::npos || end < start) {
            return {};
        }
        return envelope.substr(start, end - start);
    }

    void reset() {
        if (handle_ != nullptr) {
            nai_client_free(handle_);
            handle_ = nullptr;
        }
    }

    NaiClient* handle_ = nullptr;
};

inline std::string stateless(const char* method, const char* payload = nullptr) {
    NaiBuffer out{nullptr, 0, 0};
    const int status = nai_call(nullptr, method, payload, &out);
    if (status != 0) {
        throw Error(R"({"ok":false,"error":{"kind":"internal","reason":"nai_call failed"}})");
    }
    auto envelope = detail::take(out);
    if (envelope.find("\"ok\":true") == std::string::npos) {
        throw Error(std::move(envelope));
    }
    const std::string needle = "\"value\":";
    const auto position = envelope.find(needle);
    if (position == std::string::npos) {
        return {};
    }
    const auto start = position + needle.size();
    const auto end = envelope.rfind('}');
    return end == std::string::npos ? std::string{} : envelope.substr(start, end - start);
}

/// The SDK version, for example `0.3.0`.
inline std::string version() {
    const auto value = stateless("version");
    // `value` is a JSON string literal; unwrap it so callers get the version.
    if (value.size() >= 2 && value.front() == '"' && value.back() == '"') {
        return detail::string_field("{\"value\":" + value + "}", "value");
    }
    return value;
}
/// The model catalog, as a JSON array.
inline std::string list_models() { return stateless("list_models"); }
/// The Chrome header block, as a JSON object.
inline std::string browser_headers() { return stateless("browser_headers"); }
/// NovelAI's explanation for a documented code, or empty when undocumented.
inline std::string error_explanation(std::uint16_t code) {
    const std::string payload = "{\"code\":" + std::to_string(code) + "}";
    const auto value = stateless("error_explanation", payload.c_str());
    if (value.size() >= 2 && value.front() == '"' && value.back() == '"') {
        return detail::string_field("{\"value\":" + value + "}", "value");
    }
    return {};
}
/// The 64-character login key.
inline std::string derive_access_key(const std::string& username, const std::string& password) {
    const std::string payload =
        "{\"username\":" + Client::quote(username) + ",\"password\":" + Client::quote(password) + "}";
    return detail::string_field(
        "{\"value\":" + stateless("derive_access_key", payload.c_str()) + "}", "value");
}

}  // namespace novelai
