// Synthesizable, technology-independent RTL for backend flow testing.
// Ordinary logic ports only: no IO cell, standard-cell or memory-macro instances.
`timescale 1ns/1ps
`default_nettype none
module case2_alu (
    input wire clock,
    input wire reset,
    input wire [7:0] data_in,
    output wire [31:0] data_out
);
    wire [31:0] operand = {data_in, data_in ^ 8'h3c, ~data_in, data_in};
    wire [255:0] pipeline;
    genvar stage;
    generate
        for (stage = 0; stage < 8; stage = stage + 1) begin : g_stage
            localparam [31:0] BIAS = 32'h10203041 + stage;
            reg [31:0] value;
            wire [31:0] previous;
            if (stage == 0) begin : g_first
                assign previous = operand;
            end else begin : g_next
                assign previous = pipeline[(stage - 1) * 32 +: 32];
            end
            always @(posedge clock) begin
                if (reset)
                    value <= BIAS;
                else begin
                    case (data_in[1:0])
                        2'b00: value <= previous + operand + BIAS;
                        2'b01: value <= previous ^ {value[28:0], value[31:29]} ^ operand;
                        2'b10: value <= {previous[15:0], previous[31:16]} + operand;
                        2'b11: value <= previous - value + BIAS;
                    endcase
                end
            end
            assign pipeline[stage * 32 +: 32] = value;
        end
    endgenerate
    assign data_out = pipeline[31:0] ^ pipeline[63:32]
                    ^ pipeline[95:64] ^ pipeline[127:96]
                    ^ pipeline[159:128] ^ pipeline[191:160]
                    ^ pipeline[223:192] ^ pipeline[255:224];
endmodule

`default_nettype wire
