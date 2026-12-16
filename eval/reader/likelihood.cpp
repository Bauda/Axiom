// Local likelihood worker for 061. Link against the b13335 public C API.
// Input is a little-endian length pair and mode followed by the UTF-8 bytes.
// No model outputs, HTTP, input paths from the wire or sampling.
#include <llama.h>
#include <ggml-backend.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <limits>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

namespace {
constexpr int kLimit = 2048;
constexpr int kSuffix = 256;
using Ids = std::vector<llama_token>;

void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

double logp(const float* row, int width, int id) {
    require(row && id >= 0 && id < width, "bad logit index");
    double maximum = *std::max_element(row, row + width);
    double sum = 0;
    for (int i = 0; i < width; ++i) {
        require(std::isfinite(row[i]), "nonfinite logit");
        sum += std::exp(double(row[i]) - maximum);
    }
    return (double(row[id]) - maximum) - std::log(sum);
}

void selftest() {
    float a[] = {-10000, -10000, -10000};
    float b[] = {1000, -1000, 1000, 999};
    require(std::abs(logp(a, 3, 0) + std::log(3.0)) < 1e-12, "equal logits");
    require(std::abs(logp(b, 4, 1) + 2000 + std::log(2.0 + std::exp(-1.0))) < 1e-12,
            "small tail");
    double mass = 0;
    for (int i = 0; i < 4; ++i) mass += std::exp(logp(b, 4, i));
    require(std::abs(mass - 1) < 1e-12, "bad normalizer");
    b[1] = std::numeric_limits<float>::quiet_NaN();
    try { logp(b, 4, 0); }
    catch (const std::runtime_error&) { std::cout << "ok\n"; return; }
    throw std::runtime_error("accepted a nonfinite value");
}

Ids tokens(const llama_vocab* vocab, const std::string& text, bool prompt) {
    Ids result(text.size() + 16);
    int n = llama_tokenize(vocab, text.data(), int(text.size()), result.data(),
                           int(result.size()), prompt, prompt);
    require(n > 0 && n <= int(result.size()), "bad tokenization");
    result.resize(n);
    return result;
}

template <class T>
void array(const std::vector<T>& values) {
    std::cout << '[';
    for (size_t i = 0; i < values.size(); ++i) {
        if (i) std::cout << ',';
        std::cout << values[i];
    }
    std::cout << ']';
}

std::vector<double> score(llama_context* ctx, int width, const Ids& all,
                          int start, bool serial) {
    auto mem = llama_get_memory(ctx);
    require(mem != nullptr, "missing memory");
    llama_memory_clear(mem, true);
    require(llama_memory_seq_pos_max(mem, 0) == -1, "cache reset failed");
    using Batch = std::unique_ptr<llama_batch_ext, decltype(&llama_batch_ext_free)>;
    Batch batch(llama_batch_ext_init(ctx), llama_batch_ext_free);
    require(bool(batch), "missing batch");
    std::vector<double> ll;
    // The row at i gives P(token i+1 | tokens 0 ... i). Never decode
    // the final suffix token. Its likelihood is read from the row before it.
    const int last = int(all.size()) - 1;
    for (int lo = 0; lo < last;) {
        const int hi = serial ? std::max(start, lo + 1) : last;
        llama_batch_ext_clear(batch.get());
        for (int i = lo; i < hi; ++i) {
            const int j = llama_batch_ext_add_token(batch.get(), 0, all[i]);
            const llama_pos pos = i;
            require(j == i - lo && llama_batch_ext_set_pos(batch.get(), j, &pos)
                    && llama_batch_ext_set_output_logits(batch.get(), j, i + 1 >= start),
                    "batch creation failed");
        }
        require(llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, batch.get()) == 0,
                "decode failed");
        for (int i = std::max(lo, start - 1); i < hi; ++i) {
            const float* row = llama_get_logits_ith(ctx, serial ? -1 : i - lo);
            ll.push_back(logp(row, width, all[i + 1]));
        }
        lo = hi;
    }
    require(ll.size() == all.size() - start, "missing likelihood");
    return ll;
}

void serve(llama_context* ctx, const llama_vocab* vocab) {
    const int width = llama_vocab_n_tokens(vocab);
    std::cout << std::setprecision(17) << "{\"vocab\":" << width
              << ",\"ctx\":" << (ctx ? llama_n_ctx(ctx) : 0) << '}' << std::endl;
    while (std::cin.peek() != EOF) {
        uint32_t header[3] = {};
        std::cin.read(reinterpret_cast<char*>(header), sizeof header);
        require(std::cin && header[0] && header[0] <= 32768 && header[1] &&
                header[1] <= 1024 && header[2] <= 1, "bad header");
        std::string left(header[0], '\0'), right(header[1], '\0');
        std::cin.read(left.data(), header[0]);
        std::cin.read(right.data(), header[1]);
        require(bool(std::cin), "truncated input");
        Ids all = tokens(vocab, left, true);
        int start = int(all.size());
        const Ids suffix = tokens(vocab, right, false);
        all.insert(all.end(), suffix.begin(), suffix.end());
        require(all == tokens(vocab, left + right, true), "split token");
        bool fits = all.size() <= kLimit && suffix.size() <= kSuffix;
        std::vector<double> ll;
        if (ctx && fits) ll = score(ctx, width, all, start, header[2] != 0);
        std::cout << "{\"prefix\":" << start << ",\"suffix\":";
        array(suffix);
        std::cout << ",\"logp\":";
        array(ll);
        std::cout << '}' << std::endl;
    }
}
} // namespace

int main(int argc, char** argv) try {
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
#endif
    if (argc == 2 && std::string(argv[1]) == "--selftest") {
        selftest();
        return 0;
    }
    require(argc == 4, "expected mode, GGUF, library directory");
    const bool vocab = std::string(argv[1]) == "--tokens";
    require(vocab || std::string(argv[1]) == "--score", "bad mode");
    if (!vocab) {
        ggml_backend_load_all_from_path(argv[3]);
        require(ggml_backend_dev_by_type(GGML_BACKEND_DEVICE_TYPE_GPU) != nullptr,
                "GPU is required");
    }
    llama_backend_init();
    auto mp = llama_model_default_params();
    mp.n_gpu_layers = vocab ? 0 : 99;
    mp.vocab_only = vocab;
    llama_model* model = llama_model_load_from_file(argv[2], mp);
    require(model != nullptr, "load failed");
    llama_context* ctx = nullptr;
    if (!vocab) {
        auto cp = llama_context_default_params();
        cp.n_ctx = cp.n_batch = kLimit;
        cp.n_ubatch = cp.n_outputs_max = cp.n_outputs_max_per_seq = kSuffix;
        cp.n_seq_max = 1;
        cp.n_threads = cp.n_threads_batch = 4;
        cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED;
        ctx = llama_init_from_model(model, cp);
        require(ctx && llama_n_ctx(ctx) == kLimit, "context failed");
    }
    serve(ctx, llama_model_get_vocab(model));
    if (ctx) llama_free(ctx);
    llama_model_free(model);
    llama_backend_free();
    return 0;
} catch (const std::exception& e) {
    std::cerr << "worker failed " << e.what() << '\n';
    return 1;
}
