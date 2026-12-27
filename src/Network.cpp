#include "cynam/Network.h"
#include <utility>
namespace cynam {
Status loadNetwork(std::span<const std::byte> bytes, NetworkShape expected,
                   std::shared_ptr<const cydsp::DenseNetwork>& result) noexcept {
    std::shared_ptr<const cydsp::DenseNetwork> network;
    if (const auto status = cydsp::DenseNetwork::load(bytes, network); status != Status::ok)
        return status;
    const auto& info = network->info();
    if (info.inputs != expected.inputs || info.outputs != expected.outputs)
        return Status::channel_mismatch;
    result = std::move(network);
    return Status::ok;
}
} // namespace cynam
