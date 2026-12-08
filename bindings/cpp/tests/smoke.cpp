#include <cstdio>
#include <string>

#include "novelai/image_sdk.hpp"

namespace {

int failures = 0;

void check(bool condition, const char* message) {
    if (!condition) {
        std::fprintf(stderr, "FAIL: %s\n", message);
        ++failures;
    }
}

}  // namespace

int main() {
    const auto version = novelai::version();
    check(version.rfind("0.", 0) == 0, "version is not a bare version string");
    std::printf("version=%s\n", version.c_str());

    const auto models = novelai::list_models();
    check(models.front() == '[', "model catalog is not an array");
    check(models.find("nai-diffusion") != std::string::npos, "model catalog has no ids");

    const auto headers = novelai::browser_headers();
    check(headers.find("User-Agent") != std::string::npos, "missing User-Agent");

    const auto explanation = novelai::error_explanation(401);
    check(explanation.find("authentication") != std::string::npos, "missing explanation");
    check(novelai::error_explanation(599).empty(), "undocumented code should be empty");

    const auto key = novelai::derive_access_key("user", "pass");
    check(key.size() == 64, "expected a 64-character key");

    const std::string token(64, 'a');
    novelai::Client client("{\"token\":\"" + token + "\"}");
    const auto estimate = client.estimate_anlas_cost(
        R"({"prompt":"1girl","width":832,"height":1216})");
    check(estimate.find("\"anlas\"") != std::string::npos, "missing Anlas estimate");
    std::printf("estimate=%s\n", estimate.c_str());

    try {
        client.estimate_anlas_cost(R"({"prompt":""})");
        check(false, "an empty prompt should be rejected");
    } catch (const novelai::Error& error) {
        check(error.kind() == "validation", "unexpected error kind");
        std::printf("validation=%s\n", error.what());
    }

    if (failures != 0) {
        return 1;
    }
    std::puts("ok");
    return 0;
}
