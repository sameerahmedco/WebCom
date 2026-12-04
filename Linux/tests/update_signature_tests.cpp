#include "update_signature.h"
#include <openssl/evp.h>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#define CHECK(condition) do { if(!(condition)) { std::fprintf(stderr, "Ed25519 test failed at line %d: %s\n", __LINE__, #condition); return 1; } } while(false)
namespace {
std::string hex(const unsigned char* data, std::size_t size) {
    static constexpr char kHex[] = "0123456789abcdef";
    std::string result;
    for(std::size_t i = 0; i < size; ++i) {
        result += kHex[data[i] >> 4];
        result += kHex[data[i] & 15];
    }
    return result;
}
}
int main() {
    using namespace webcom::linux_update_security;
    // Standard test-only private seed; never use this key in a release.
    const std::array<unsigned char, 32> seed = {0x9d,0x61,0xb1,0x9d,0xef,0xfd,0x5a,0x60,
        0xba,0x84,0x4a,0xf4,0x92,0xec,0x2c,0xc4,0x44,0x49,0xc5,0x69,0x7b,0x32,0x69,0x19,
        0x70,0x3b,0xac,0x03,0x1c,0xae,0x7f,0x60};
    using Key = std::unique_ptr<EVP_PKEY, decltype(&EVP_PKEY_free)>;
    using Ctx = std::unique_ptr<EVP_MD_CTX, decltype(&EVP_MD_CTX_free)>;
    Key key(EVP_PKEY_new_raw_private_key(EVP_PKEY_ED25519, nullptr, seed.data(), seed.size()), EVP_PKEY_free);
    CHECK(key);
    std::array<unsigned char, 32> public_key{};
    std::size_t public_len = public_key.size();
    CHECK(EVP_PKEY_get_raw_public_key(key.get(), public_key.data(), &public_len) == 1);
    CHECK(public_len == 32);
    const std::string pub = hex(public_key.data(), public_key.size());
    const std::string text = "WEBCOM_LINUX_RELEASE\t1\nversion\t3.0.0\nchannel\tstable\n";
    std::array<unsigned char, 64> signature{};
    std::size_t signature_len = signature.size();
    Ctx ctx(EVP_MD_CTX_new(), EVP_MD_CTX_free);
    CHECK(ctx);
    CHECK(EVP_DigestSignInit(ctx.get(), nullptr, nullptr, nullptr, key.get()) == 1);
    CHECK(EVP_DigestSign(ctx.get(), signature.data(), &signature_len,
                          reinterpret_cast<const unsigned char*>(text.data()), text.size()) == 1);
    CHECK(signature_len == 64);
    const std::string sig = hex(signature.data(), signature.size());

    CHECK(IsValidPublicKey(pub));
    CHECK(VerifyManifestSignature(text, sig, pub));
    auto uppercase = pub;
    for(char& c: uppercase) if(c >= 'a' && c <= 'f') c = static_cast<char>(c - 'a' + 'A');
    CHECK(VerifyManifestSignature(text, sig, uppercase));
    CHECK(!VerifyManifestSignature(text + "\n", sig, pub));
    CHECK(!VerifyManifestSignature("", sig, pub));
    CHECK(!VerifyManifestSignature(text, sig.substr(0, 127), pub));
    CHECK(!VerifyManifestSignature(text, sig + "00", pub));
    CHECK(!VerifyManifestSignature(text, sig + "\n", pub));
    CHECK(!VerifyManifestSignature(text, sig, ""));
    CHECK(!VerifyManifestSignature(text, sig, pub.substr(1)));
    CHECK(!IsValidPublicKey(""));
    CHECK(!IsValidPublicKey("0" + pub));
    auto changed_signature = sig;
    changed_signature[7] = changed_signature[7] == '0' ? '1' : '0';
    CHECK(!VerifyManifestSignature(text, changed_signature, pub));
    auto changed_key = pub;
    changed_key[0] = changed_key[0] == '0' ? '1' : '0';
    CHECK(!VerifyManifestSignature(text, sig, changed_key));
    auto invalid_hex = sig;
    invalid_hex[11] = ':';
    CHECK(!VerifyManifestSignature(text, invalid_hex, pub));
    CHECK(!VerifyManifestSignature(std::string(128 * 1024 + 1, 'x'), sig, pub));
    return 0;
}
