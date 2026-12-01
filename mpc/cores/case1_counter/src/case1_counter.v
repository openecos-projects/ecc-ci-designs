// Synthesizable, technology-independent RTL for backend flow testing.
// Ordinary logic ports only: no IO cell, standard-cell or memory-macro instances.
`timescale 1ns/1ps
`default_nettype none
module case1_counter (
    input wire clock,
    input wire reset,
    input wire [7:0] data_in,
    output wire [31:0] data_out
);
    wire [255:0] lane_state;
    genvar lane;
    generate
        for (lane = 0; lane < 8; lane = lane + 1) begin : g_counter
            localparam [31:0] STEP = lane + 1;
            reg [31:0] count;
            always @(posedge clock) begin
                if (reset)
                    count <= STEP;
                else
                    count <= count + {24'b0, data_in} + STEP;
            end
            assign lane_state[lane * 32 +: 32] = count;
        end
    endgenerate
    // All counters contribute to the observable result.
    assign data_out = lane_state[31:0] ^ lane_state[63:32]
                    ^ lane_state[95:64] ^ lane_state[127:96]
                    ^ lane_state[159:128] ^ lane_state[191:160]
                    ^ lane_state[223:192] ^ lane_state[255:224];
endmodule

`default_nettype wire
